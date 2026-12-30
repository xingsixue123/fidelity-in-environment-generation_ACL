// Testbench for the 8x4 simple RAM (Prob030).
// Cycle based: edge P, sample A at P+2, drive new inputs at P+3, sample B at P+8.
// Unspecified in the prompt and therefore never exercised:
//   * addresses >= 8 (only 0..7 are driven),
//   * simultaneous read and write of the SAME address in one cycle,
//   * enables asserted while rst_n is low,
//   * reading a location that was not written since the last (non-initial) reset (memory content after a mid-run reset).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] rd_ref, rd_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_dut));

    reg [7:0] known;     // locations whose content is defined (initially all: 0)

    task check;
        input [255:0] tag;
        begin
            samples = samples + 1;
            if (rd_ref !== rd_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (%0s): read_data ref=%h dut=%h (ren=%b raddr=%0d wen=%b waddr=%0d wdata=%h)",
                             $time, tag, rd_ref, rd_dut, read_en, read_addr, write_en, write_addr, write_data);
            end
        end
    endtask

    task cycle;   // at P+3
        begin
            #5 check("B");
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    // one transaction cycle with explicit values
    task txn;
        input        ren;
        input [2:0]  ra;
        input        wen;
        input [2:0]  wa;
        input [3:0]  wd;
        begin
            read_en = ren; read_addr = {5'b0, ra};
            write_en = wen; write_addr = {5'b0, wa}; write_data = wd;
            if (ren && wen && ra == wa) begin
                $display("TB BUG: same-address read/write requested");
                $finish;
            end
            if (ren && !known[ra]) begin
                $display("TB BUG: read of unknown location");
                $finish;
            end
            cycle;
            if (wen) known[wa] = 1'b1;
        end
    endtask

    task idle_en;
        begin read_en = 0; write_en = 0; end
    endtask

    // random transaction respecting the restrictions; prd/pwr = percent probability of read / write
    task rnd_txn;
        input integer prd;
        input integer pwr;
        reg ren, wen;
        reg [2:0] ra, wa;
        reg [3:0] wd;
        integer tries;
        begin
            ren = ($urandom % 100) < prd;
            wen = ($urandom % 100) < pwr;
            wa  = $urandom;
            wd  = $urandom;
            ra  = $urandom;
            if (ren) begin
                tries = 0;
                while ((!known[ra] || (wen && ra == wa)) && tries < 40) begin ra = $urandom; tries = tries + 1; end
                if (!known[ra] || (wen && ra == wa)) ren = 0;
            end
            // read_addr / write_addr are don't-care when disabled but kept in range
            txn(ren, ra, wen, wa, wd);
        end
    endtask

    // asynchronous reset pulse missing every edge: contents become unknown
    task rst_pulse;
        begin
            idle_en;
            rst_n = 0; known = 8'h00;
            #1; fork begin #1; check("pulse-asserted"); end join_none   // read_data must be 0 at once
            #3 rst_n = 1;                 // P+7
            #1; fork begin #1; check("pulse-released"); end join_none
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    task rst_hold;
        input integer n;
        integer i;
        begin
            idle_en;
            rst_n = 0; known = 8'h00;
            #1; fork begin #1; check("hold-asserted"); end join_none
            for (i = 0; i < n; i = i + 1) cycle;
            rst_n = 1;
            #1; fork begin #1; check("hold-released"); end join_none
            cycle;                        // enables low for the first edge after release
        end
    endtask

    // reset low across an edge, released at P+8 (1 time unit... two before the next edge)
    task rst_late;
        begin
            idle_en;
            rst_n = 0; known = 8'h00;
            #1; fork begin #1; check("late-asserted"); end join_none
            #4 check("late-held");
            rst_n = 1;                    // P+8
            #1; fork begin #1; check("late-released"); end join_none
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    integer i, j, k, e;
    reg [3:0] pat;
    initial begin
        rst_n = 1; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        known = 8'hFF;                    // initial content: all zero
        #1 rst_n = 0;
        #1; fork begin #1; check("init-reset"); end join_none
        @(posedge clk);
        #2 check("A");
        #1;
        cycle; cycle;
        rst_n = 1;
        #1; fork begin #1; check("released"); end join_none
        cycle;

        // 1. all locations read 0 (initialised to 0000); read_en low holds
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 0, 0, 4'h0);
        for (i = 0; i < 8; i = i + 1) txn(0, i[2:0], 0, 0, 4'h0);
        // write_en low must not write (write_data nonzero)
        for (i = 0; i < 8; i = i + 1) begin write_en = 0; write_addr = i; write_data = 4'hF; txn(0, 0, 0, i[2:0], 4'hF); end
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 0, 0, 4'h5);

        // 2. write distinct patterns, read back (each pattern value and each location)
        for (i = 0; i < 8; i = i + 1) txn(0, 0, 1, i[2:0], (i * 5 + 3) & 4'hF);
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 0, 0, 4'h0);
        for (i = 7; i >= 0; i = i - 1) txn(1, i[2:0], 0, 0, 4'h0);
        // read_en low: read_data must hold although read_addr changes / data written elsewhere
        txn(1, 3'd2, 0, 0, 4'h0);
        for (i = 0; i < 8; i = i + 1) txn(0, i[2:0], 1, (i + 4) & 7, 4'hA);
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 0, 0, 4'h0);
        // write then read the same location in consecutive cycles, all locations and data values
        for (i = 0; i < 16; i = i + 1) begin
            txn(0, 0, 1, i[2:0], i[3:0]);
            txn(1, i[2:0], 0, 0, 4'h0);
        end
        // simultaneous read and write on different locations
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 1, (i + 1) & 7, ~i[3:0]);
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 1, (i + 3) & 7, i[3:0] ^ 4'h9);
        // back-to-back reads with address changes every cycle
        for (i = 0; i < 40; i = i + 1) txn(1, (i * 3) & 7, 0, 0, 4'h0);
        // back-to-back writes to the same location, then read
        for (i = 0; i < 16; i = i + 1) txn(0, 0, 1, 3'd5, i[3:0]);
        txn(1, 3'd5, 0, 0, 4'h0);

        // 3. reset with nonzero read_data
        txn(1, 3'd5, 0, 0, 4'h0);
        rst_pulse;
        // after a reset only locations written afterwards may be read
        for (i = 0; i < 8; i = i + 1) txn(0, 0, 1, i[2:0], (i ^ 4'hC));
        for (i = 0; i < 8; i = i + 1) txn(1, i[2:0], 0, 0, 4'h0);

        // 4. random epochs, with the different kinds of reset in between
        for (e = 0; e < 60; e = e + 1) begin
            for (j = 0; j < 40 + (e % 5) * 20; j = j + 1) begin
                case (e % 4)
                    0: rnd_txn(50, 50);
                    1: rnd_txn(80, 30);
                    2: rnd_txn(30, 80);
                    3: rnd_txn(90, 90);
                endcase
            end
            // make sure read_data is nonzero-ish when reset hits: do one read of a known nonzero value if possible
            for (k = 0; k < 8; k = k + 1) if (known[k]) begin txn(1, k[2:0], 0, 0, 4'h0); k = 8; end
            case (e % 3)
                0: rst_pulse;
                1: rst_hold(1 + (e % 4));
                2: rst_late;
            endcase
            // rebuild some contents
            for (i = 0; i < (e % 8) + 1; i = i + 1) txn(0, 0, 1, $urandom, $urandom);
        end
        // pure read hold test after a final epoch
        for (i = 0; i < 30; i = i + 1) rnd_txn(60, 60);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
