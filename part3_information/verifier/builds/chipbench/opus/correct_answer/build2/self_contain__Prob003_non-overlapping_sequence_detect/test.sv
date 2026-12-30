`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// data changes only right after a negedge (rst_n also at explicit off-edge times: asynchronous reset).
// match / not_match are compared 1 ps before every clock edge (both edges).
// Groups of 6 bits start with the first posedge after reset release (reset is always released at a negedge).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data;
    wire  match_ref, match_dut, not_match_ref, not_match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_m = 0, errt_m = 0, err_n = 0, errt_n = 0;
    int n_match = 0, n_not = 0;
    integer seed = 4242;

    task automatic check();
        samples++;
        if (match_ref === 1'b1) n_match++;
        if (not_match_ref === 1'b1) n_not++;
        if ({match_ref, not_match_ref} !== {match_dut, not_match_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (match_ref !== match_dut) begin
            if (err_m == 0) errt_m = $time;
            err_m++;
        end
        if (not_match_ref !== not_match_dut) begin
            if (err_n == 0) errt_n = $time;
            err_n++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    localparam logic [5:0] PAT = 6'b011100;

    task automatic send(input logic b);
        data = b;
        @(negedge clk);
    endtask

    task automatic send_bits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    task automatic send_rand(input int n);
        for (int i = 0; i < n; i++) send($urandom_range(0, 1));
    endtask

    // one 6-bit group: matching, one-bit-off, or random
    task automatic send_group();
        case ($urandom_range(0, 5))
            0, 1, 2: send_bits(PAT, 6);
            3, 4:    send_bits(PAT ^ (6'h1 << $urandom_range(0, 5)), 6);
            default: send_bits($urandom_range(0, 63), 6);
        endcase
    endtask

    task automatic do_reset_release();
        @(negedge clk); @(negedge clk);
        data = 1'b0;
        rst_n = 1'b1;
    endtask

    initial begin
        void'($urandom(seed));
        data = 1'b0;
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;

        // directed groups
        send_bits(PAT, 6);
        send_bits(PAT, 6);
        send_bits(PAT, 6);
        for (int k = 5; k >= 0; k--) begin     // each single-bit error, incl. a wrong first bit
            send_bits(PAT ^ (6'h1 << k), 6);
            send_bits(PAT, 6);
        end
        send_bits(6'b111111, 6); send_bits(6'b000000, 6); send_bits(6'b100000, 6);
        send_bits(PAT, 6);
        // pattern straddling two groups (a sliding detector would fire)
        send_bits({3'b000, PAT, 3'b000}, 12);
        send_bits({1'b1, PAT, 5'b11111}, 12);
        send_bits({4'b0000, PAT, 2'b00}, 12);
        send_bits({2'b01, PAT, 4'b1110}, 12);
        send_bits({5'b01110, PAT, 1'b0}, 12);
        // pattern repeated with a 7-bit period (misaligns groups)
        for (int k = 0; k < 6; k++) send_bits({1'b0, PAT}, 7);
        send_bits(PAT, 6);

        // random groups
        for (int it = 0; it < 250; it++) send_group();
        // fully random bits (multiple of 6, so group alignment of the stimulus is kept)
        send_rand(300);
        for (int it = 0; it < 60; it++) send_group();

        // ---- asynchronous reset asserted between edges right after a group's 6th bit (pulse must drop at once)
        send_bits(PAT, 6);
        send_bits(PAT >> 1, 5);
        data = PAT[0];
        @(posedge clk); #2 rst_n = 1'b0;   // match rises at this edge in a sync-reset design
        do_reset_release();
        send_bits(PAT, 6);
        send_bits((PAT ^ 6'b000100) >> 1, 5);
        data = PAT[0];
        @(posedge clk); #2 rst_n = 1'b0;   // not_match
        do_reset_release();
        send_bits(PAT, 6);
        data = 1'b1;
        @(posedge clk); #2 rst_n = 1'b0;   // first bit of the next group consumed, then reset
        do_reset_release();

        // ---- reset in the middle of a group: the group restarts after release
        for (int k = 1; k <= 5; k++) begin
            send_bits(PAT, 6);
            send_bits(PAT >> (6 - k), k);   // first k bits of a matching group
            data = 1'b0;
            @(posedge clk); #3 rst_n = 1'b0;
            do_reset_release();
            send_bits(PAT, 6);
            send_bits(PAT, 6);
            send_group(); send_group();
        end

        // ---- short reset pulses covering no clock edge (asynchronous reset must act)
        for (int k = 0; k <= 5; k++) begin
            send_bits(PAT, 6);
            send_bits(PAT >> (6 - k), k);
            data = $urandom_range(0, 1);
            @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
            @(negedge clk);
            send_bits(PAT, 6);
            send_bits(PAT, 6);
            send_group();
        end
        // short pulse right after the 6th bit of a group (the pulse must be cut, next group restarts)
        send_bits(PAT >> 1, 5);
        data = PAT[0];
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        send_bits(PAT, 6);
        send_bits((PAT ^ 6'b001000) >> 1, 5);
        data = 1'b1;
        @(posedge clk); #2 rst_n = 1'b0; #1 rst_n = 1'b1;
        @(negedge clk);
        send_bits(PAT, 6);
        send_bits(PAT, 6);

        for (int it = 0; it < 100; it++) send_group();
        send_rand(5);
        #1 $finish;
    end

    final begin
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (err_n) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", err_n, errt_n);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
