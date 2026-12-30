`timescale 1ns/1ps
// Testbench for the 8x4 RAM with registered read and active-low asynchronous reset.
// Clock period 20 (posedge at 10, 30, ...; negedge at 20, 40, ...). Inputs change at the negedge N, reset also at
// P+3 / P+6 / N+8 (between clock edges). Samples: N+2, N+9 (before posedge), P+1, and after mid-cycle reset events.
// What is NOT compared (prompt silent): anything before the first reset edge; addresses >= 8 are never driven;
// whether a reset also clears the memory array (vs. only read_data) is left open: after a reset, read_data is only
// compared when the location read since that reset was either never non-zero beforehand or rewritten after the
// reset (see unc[] tracking). Writes attempted while rst_n is low are treated the same way (uncertain location).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg        rst_n, read_en, write_en;
    reg  [7:0] read_addr, write_addr;
    reg  [3:0] write_data;
    wire [3:0] r_rd, d_rd;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(r_rd));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(d_rd));

    integer errors  = 0;
    integer samples = 0;
    reg armed = 1'b0;

    // ---- bookkeeping of "uncertain" memory locations (see header) ----
    reg [3:0] tmem [0:7];
    reg [7:0] unc;
    reg       rd_unc;
    integer   qq;
    initial begin
        for (qq = 0; qq < 8; qq = qq + 1) tmem[qq] = 4'b0;
        unc = 8'b0;
        rd_unc = 1'b0;
    end

    task automatic reset_event;
        integer q;
        begin
            for (q = 0; q < 8; q = q + 1) begin
                if (tmem[q] !== 4'b0) unc[q] = 1'b1;
                tmem[q] = 4'b0;
            end
            rd_unc = 1'b0;
        end
    endtask

    always @(negedge rst_n) reset_event;

    always @(posedge clk) begin
        if (rst_n === 1'b0) begin
            if (write_en && write_data != 4'b0) unc[write_addr[2:0]] = 1'b1;
            reset_event;
        end else begin
            if (read_en) rd_unc = unc[read_addr[2:0]];
            if (write_en) begin
                tmem[write_addr[2:0]] = write_data;
                unc[write_addr[2:0]]  = 1'b0;
            end
        end
    end

    task automatic chk;
        begin
            if (armed && !rd_unc) begin
                samples = samples + 1;
                if (r_rd !== d_rd) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b re=%b we=%b ra=%0d wa=%0d wd=%h exp=%h got=%h",
                                 $time, rst_n, read_en, write_en, read_addr, write_addr, write_data, r_rd, d_rd);
                end
            end
        end
    endtask

    // one clock cycle, entered at a negedge right after the inputs were set
    // mid: 0 none; 1 assert rst_n at P+3; 2 assert at P+3, release P+6; 3 release at P+3; 5 release N+8; 6 assert N+8
    task automatic cyc(input integer mid);
        begin
            #2 chk;
            if (mid == 5)      begin #6 rst_n = 1'b1; #1 chk; end
            else if (mid == 6) begin #6 rst_n = 1'b0; #1 chk; end
            else               begin #7 chk; end
            @(posedge clk);
            #1 chk;
            case (mid)
                1: begin #2 rst_n = 1'b0; #1 chk; end
                2: begin #2 rst_n = 1'b0; #1 chk; #2 rst_n = 1'b1; #1 chk; end
                3: begin #2 rst_n = 1'b1; #1 chk; end
                default: ;
            endcase
            @(negedge clk);
        end
    endtask

    task automatic st(input re, input we, input [2:0] ra, input [2:0] wa, input [3:0] wd, input rn, input integer mid);
        begin
            read_en = re; write_en = we; read_addr = {5'b0, ra}; write_addr = {5'b0, wa}; write_data = wd; rst_n = rn;
            cyc(mid);
        end
    endtask

    integer i, j, k;
    integer seed = 32'h30303030;
    reg [31:0] r;

    initial begin
        rst_n = 1'b1; read_en = 1'b0; write_en = 1'b0; read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        #3 rst_n = 1'b0;                // real falling edge of rst_n before the first clock edge (t=10)
        @(posedge clk);
        #1 armed = 1'b1;
        @(negedge clk);
        // initial reset phase (some cycles with read_en high during reset: read_data must stay 0)
        st(0, 0, 0, 0, 4'h0, 0, 0);
        st(1, 0, 3, 0, 4'h0, 0, 0);
        st(1, 0, 5, 0, 4'h0, 0, 0);
        // after reset: all locations read as 0000 (initialised)
        for (i = 0; i < 8; i = i + 1) st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        st(0, 0, 0, 0, 4'h0, 1, 0);
        // fill: write distinct non-zero data, no read
        for (i = 0; i < 8; i = i + 1) st(0, 1, 0, i[2:0], (4'h3 + 4'd2 * i[3:0]) | 4'h1, 1, 0);
        // read back each, one at a time (one-cycle latency)
        for (i = 0; i < 8; i = i + 1) st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        // read_en=0: read_data must hold while read_addr changes
        for (i = 0; i < 8; i = i + 1) st(0, 0, i[2:0], 0, 4'h0, 1, 0);
        st(1, 0, 3'd2, 0, 4'h0, 1, 0);
        for (i = 0; i < 8; i = i + 1) st(0, 0, i[2:0] ^ 3'd5, i[2:0], 4'hf, 1, 0);
        // write_en=0: data must not be written (different data on wd lines)
        for (i = 0; i < 8; i = i + 1) st(0, 0, 0, i[2:0], 4'ha, 1, 0);
        for (i = 0; i < 8; i = i + 1) st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        // read-during-write: same address same cycle -> old value, then new value next read
        for (i = 0; i < 8; i = i + 1) begin
            st(1, 1, i[2:0], i[2:0], ~(4'h3 + i[3:0]) , 1, 0);
            st(1, 0, i[2:0], 0, 4'h0, 1, 0);
            st(1, 1, i[2:0], i[2:0], i[3:0] ^ 4'h9, 1, 0);
            st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        end
        // simultaneous read/write to different addresses, write 0 and F values
        for (i = 0; i < 8; i = i + 1) begin
            st(1, 1, i[2:0], i[2:0] + 3'd1, 4'h0, 1, 0);
            st(1, 1, i[2:0] + 3'd1, i[2:0], 4'hf, 1, 0);
            st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        end
        // asynchronous reset checks: nonzero read_data, then reset between edges (mid=1,2), read_en high/low
        for (i = 0; i < 8; i = i + 1) begin
            st(0, 1, 0, i[2:0], 4'h5 + i[3:0], 1, 0);       // data nonzero (>=5)
            st(1, 0, i[2:0], 0, 4'h0, 1, 0);                // read_data != 0
            st(i[0], 0, i[2:0], 0, 4'h0, 1, 1);             // async assert at P+3, read_data must go 0 immediately
            st(1, 0, i[2:0], 0, 4'h0, 0, 0);                // still in reset with read_en: stays 0
            st(1, 0, i[2:0], 0, 4'h0, 0, 3);                // release at P+3
            for (j = 0; j < 8; j = j + 1) st(1, 0, j[2:0], 0, 4'h0, 1, 0);   // location content after reset: uncertain ones skipped
            for (j = 0; j < 8; j = j + 1) st(0, 1, 0, j[2:0], 4'h9 - j[3:0], 1, 0);
            for (j = 0; j < 8; j = j + 1) st(1, 0, j[2:0], 0, 4'h0, 1, 0);
            st(1, 0, i[2:0], 0, 4'h0, 1, 2);                // pulse between clock edges (no edge while low)
            st(0, 0, i[2:0], 0, 4'h0, 1, 0);
            st(1, 1, i[2:0], i[2:0], 4'hc, 1, 6);           // assert just before the edge: this edge must not read/write
            st(1, 0, i[2:0], 0, 4'h0, 0, 5);                // release just before the edge: this edge reads
            st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        end
        // reset at the negedge with a pending read (read_data nonzero beforehand)
        for (i = 0; i < 4; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) st(0, 1, 0, j[2:0], 4'hf - j[3:0], 1, 0);
            st(1, 0, 3'd1, 0, 4'h0, 1, 0);
            st(1, 0, 3'd1, 0, 4'h0, 0, 0);
            st(1, 0, 3'd2, 0, 4'h0, 1, 0);
            st(1, 0, 3'd3, 0, 4'h0, 1, 0);
        end
        // random phase 1: mostly no reset; random ops
        for (k = 0; k < 6000; k = k + 1) begin
            r = $random(seed);
            j = 0;
            if (r[27:24] == 4'd0) begin
                case (r[30:28])
                    3'd0: j = 1; 3'd1: j = 2; 3'd2: j = 3; 3'd3: j = 5; 3'd4: j = 6; default: j = 0;
                endcase
            end
            st(r[0] | r[1], r[2] | r[3], r[6:4], (r[9] && r[10]) ? r[6:4] : r[14:12], r[19:16],
               (r[23:20] != 4'd0) || (k < 30), j);
        end
        // random phase 2: write-heavy / read-heavy bursts, small address range, rare resets
        for (k = 0; k < 4000; k = k + 1) begin
            r = $random(seed);
            st(r[0], (k % 64) < 32 ? (r[1] | r[2]) : r[3] & r[4], {1'b0, r[6:5]}, {1'b0, r[8:7]}, r[12:9],
               r[20:13] != 8'd0, (r[26:21] == 6'd0) ? (r[29:27] % 4) : 0);
        end
        // final readback
        st(0, 0, 0, 0, 4'h0, 1, 0);
        for (i = 0; i < 8; i = i + 1) st(1, 0, i[2:0], 0, 4'h0, 1, 0);
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
