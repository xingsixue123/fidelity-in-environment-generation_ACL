`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// a changes only right after a negedge (rst_n also at explicit off-edge times: asynchronous reset).
// match is compared 1 ps before every clock edge (both edges).
// After every reset release the first bit sent is 0, so no detection ever depends on the
// reset value of the shift register (only on bits actually received after reset).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, a;
    wire  match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_m = 0, errt_m = 0;
    int n_match = 0;
    integer seed = 777;

    task automatic check();
        samples++;
        if (match_ref === 1'b1) n_match++;
        if (match_ref !== match_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_m == 0) errt_m = $time;
            err_m++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    task automatic send(input logic b);
        a = b;
        @(negedge clk);
    endtask

    task automatic send_bits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    task automatic send_rand(input int n);
        for (int i = 0; i < n; i++) send($urandom_range(0, 1));
    endtask

    function automatic logic [2:0] r3();
        return $urandom_range(0, 7);
    endfunction

    // one occurrence of 011 xxx 110 (random middle)
    task automatic send_pat();
        send_bits({3'b011, r3(), 3'b110}, 9);
    endtask

    // two overlapping occurrences, the second starting d bits after the first (d = 3, 4, 5)
    task automatic send_overlap(input int d);
        case (d)
            3: send_bits(12'b011_011_110_110, 12);
            4: send_bits({3'b011, 1'($urandom_range(0, 1)), 5'b01110, 1'($urandom_range(0, 1)), 3'b110}, 13);
            default: send_bits({3'b011, 2'($urandom_range(0, 3)), 4'b0110, 2'($urandom_range(0, 3)), 3'b110}, 14);
        endcase
    endtask

    initial begin
        void'($urandom(seed));
        a = 1'b0;
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;

        send(1'b0);
        // all 8 middle values, back to back
        for (int m = 0; m < 8; m++) send_bits({3'b011, m[2:0], 3'b110}, 9);
        send_rand(3);
        // overlapping occurrences
        for (int d = 3; d <= 5; d++) begin send_overlap(d); send_rand(2); end
        send_overlap(3); send_overlap(4); send_overlap(5);
        send_bits({15'b011_011_110_110_0, 2'($urandom_range(0, 3)), 3'b110}, 17);   // three overlapping (3 and 5 apart)
        send_bits(8'hFF, 8);
        // near misses: one front/back bit wrong
        for (int k = 0; k < 9; k++) begin
            if (k < 3 || k > 5) begin
                send_bits(9'b111111111, 9);
                send_bits({3'b011, r3(), 3'b110} ^ (9'h1 << k), 9);
            end
        end
        send_bits(9'b111111111, 9);

        // random stream with injected occurrences
        for (int it = 0; it < 300; it++) begin
            case ($urandom_range(0, 6))
                0, 1: send_pat();
                2:    send_overlap($urandom_range(3, 5));
                3:    send_bits({3'b011, r3(), 3'b110} ^ (9'h1 << $urandom_range(0, 8)), 9);
                default: send_rand($urandom_range(1, 10));
            endcase
        end
        send_rand(400);

        // asynchronous reset asserted between clock edges while match is high
        send_pat();
        a = 1'b1;
        @(posedge clk); #2 rst_n = 1'b0;       // match goes high at this edge; must drop at once
        @(negedge clk); a = 1'b0;
        @(negedge clk); @(negedge clk);
        rst_n = 1'b1;
        send(1'b0);
        send_pat(); send_rand(5);

        // reset while the shift register holds 011xxx11 (one bit short): it must be cleared
        send_bits(9'b111111111, 9);
        send_bits({3'b011, r3(), 2'b11}, 8);
        a = 1'b1;
        @(posedge clk); #3 rst_n = 1'b0;
        @(negedge clk); a = 1'b0;
        @(negedge clk); rst_n = 1'b1;
        send(1'b0);                            // would complete the pattern if not cleared
        send_rand(3);
        send_pat(); send_rand(3);

        // short reset pulse covering no clock edge while match is high
        send_pat();
        a = 1'b0;
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        send(1'b0);
        send_rand(10);
        // short pulse while the pattern is one bit short
        send_bits({3'b011, r3(), 2'b11}, 8);
        a = 1'b0;
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;   // sr cleared after the edge
        @(negedge clk);
        send(1'b0);
        send_rand(12);
        // short pulse right after the front/back registers were loaded
        send_pat();
        a = 1'b0;
        @(posedge clk); #2 rst_n = 1'b0; #1 rst_n = 1'b1;
        @(negedge clk);
        send(1'b0);
        send_rand(20);

        for (int it = 0; it < 150; it++) begin
            if ($urandom_range(0, 2) == 0) send_pat();
            else if ($urandom_range(0, 3) == 0) send_overlap($urandom_range(3, 5));
            else send_rand($urandom_range(1, 6));
        end
        send_rand(10);
        #1 $finish;
    end

    final begin
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
