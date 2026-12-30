module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, 25, ...

    reg  rst;
    reg  data;
    wire flag_ref, flag_dut;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors = 0;
    integer samples = 0;
    integer shown = 0;
    reg     started = 0;           // comparisons only after the first reset edge
    reg     prev_rst = 0;

    task automatic cmp;
        begin
            samples = samples + 1;
            if (flag_ref !== flag_dut) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst=%b data=%b : ref flag=%b dut flag=%b", $time, rst, data, flag_ref, flag_dut);
                end
            end
        end
    endtask

    // Called at P+3 (3 after a posedge). Applies inputs, samples B at P+8, then the next edge,
    // samples A at P'+2 and returns at P'+3.
    // Sample B is skipped in a cycle where rst is asserted (the prompt does not say whether the reset is sync or async).
    task automatic cyc(input d, input r);
        reg maskB;
        begin
            maskB = (prev_rst === 1'b1) && (r === 1'b0);
            data = d; rst = r;
            #5;
            if (started && !maskB) cmp;
            @(posedge clk);
            #2;
            if (started) cmp;
            #1;
            prev_rst = r;
        end
    endtask

    task automatic send_bits(input [31:0] bits, input integer n);   // MSB first
        integer k;
        begin
            for (k = n - 1; k >= 0; k = k - 1) cyc(bits[k], 1'b1);
        end
    endtask

    integer i, j, len, seed;
    reg [31:0] r32;

    initial begin
        rst = 0; data = 0;
        @(posedge clk); #2;
        started = 1;               // outputs defined from the first edge with rst=0
        cmp;
        #1;
        prev_rst = 0;
        cyc(0, 0);
        cyc(1, 0);                 // still in reset, data ignored
        cyc(0, 1);

        // directed patterns, each followed by zeros to flush
        send_bits(32'b1011, 4);              send_bits(32'b0000, 4);
        send_bits(32'b10110111, 8);          send_bits(32'b0000, 4);   // overlap twice
        send_bits(32'b1011011, 7);           send_bits(32'b0000, 4);
        send_bits(32'b101011, 6);            send_bits(32'b0000, 4);   // 1 0 1 0 1 1
        send_bits(32'b1011011011, 10);       send_bits(32'b0000, 4);   // 1011 011 011
        send_bits(32'b1011, 4); send_bits(32'b1011, 4); send_bits(32'b1011, 4);
        send_bits(32'b10101011, 8);          send_bits(32'b11111, 5);
        send_bits(32'b1010110110, 10);       send_bits(32'b0000, 4);
        send_bits(32'b10111011, 8);          send_bits(32'b0000, 4);
        send_bits(32'b1011_1011, 8);         send_bits(32'b0000, 4);
        send_bits(32'b110110, 6);            send_bits(32'b0000, 4);
        send_bits(32'b1001011, 7);           send_bits(32'b0000, 4);

        // exhaustive: all 12-bit streams preceded by a reset cycle (every 4096 stream, reset flushes state)
        for (i = 0; i < 4096; i = i + 1) begin
            cyc(0, 0);                       // 1-cycle reset
            send_bits(i, 12);
            cyc(0, 1); cyc(0, 1);            // let the flag pipeline finish
        end

        // random streams with a bias to produce lots of 1011 and overlaps
        for (i = 0; i < 20000; i = i + 1) begin
            case ($urandom % 4)
                0: cyc($urandom, 1);                           // plain random
                1: begin send_bits(32'b1011, 4); end           // pattern
                2: begin send_bits(32'b10110, 5); end
                3: begin send_bits(32'b1, 1); cyc($urandom, 1); end
            endcase
        end

        // random streams with random resets (1..3 cycles, at random places incl. inside patterns / the accept state)
        for (i = 0; i < 6000; i = i + 1) begin
            r32 = $urandom;
            if (r32[3:0] == 0) begin
                len = 1 + (r32[5:4] % 3);
                for (j = 0; j < len; j = j + 1) cyc($urandom, 0);
            end else if (r32[4:0] == 5'b00001) begin
                send_bits(32'b1011, 4);
                cyc(0, 0);                       // reset exactly while accept/flag are pending
                cyc($urandom, 1);
            end else if (r32[4:0] == 5'b00010) begin
                send_bits(32'b1011, 4);
                cyc($urandom, 1);
                cyc(0, 0);                       // reset when flag is high
                cyc($urandom, 1);
            end else begin
                case (r32[9:8])
                    0: cyc($urandom, 1);
                    1: send_bits(32'b1011, 4);
                    2: send_bits(32'b101, 3);
                    3: send_bits(32'b10, 2);
                endcase
            end
        end
        for (i = 0; i < 6; i = i + 1) cyc(0, 1);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
