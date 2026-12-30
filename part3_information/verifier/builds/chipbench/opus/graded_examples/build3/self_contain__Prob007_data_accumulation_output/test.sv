`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input              clk,
    output logic       rst_n,
    output logic [7:0] data_in,
    output logic       valid_a,
    output logic       ready_b
);
    int mode = 0;   // data pattern: 0 random, 1 all 255, 2 all 0, 3 random with extremes

    function automatic logic [7:0] rdata();
        case (mode)
            1: return 8'hFF;
            2: return 8'h00;
            3: return (($urandom % 3) == 0) ? 8'hFF : (($urandom % 2) ? 8'h00 : 8'($urandom));
            default: return 8'($urandom);
        endcase
    endfunction

    // synchronous inputs change 2 time units after the rising edge (posedges at 5, 15, ...)
    task automatic cyc(input logic v, input logic rb);
        @(posedge clk); #2;
        valid_a = v;
        ready_b = rb;
        data_in = rdata();
    endtask

    // reset asserted mid-phase, held over n rising edges, released mid-phase
    task automatic do_reset(input int n);
        @(posedge clk);
        #($urandom_range(3, 8)) rst_n = 1'b0;
        valid_a = $urandom; ready_b = $urandom; data_in = $urandom;
        repeat (n) @(posedge clk);
        #($urandom_range(3, 8)) rst_n = 1'b1;
    endtask

    int i, k;
    initial begin
        rst_n = 1'b1; valid_a = 1'b0; ready_b = 1'b1; data_in = 8'd0;
        #2 rst_n = 1'b0;
        valid_a = 1'b1; data_in = 8'd77;
        repeat (2) @(posedge clk);
        #4 rst_n = 1'b1;
        // full-speed transmission, both sides ready: one result every 4 cycles
        repeat (48) cyc(1'b1, 1'b1);
        // max values (sum 1020 needs 10 bits) and zeros
        mode = 1; repeat (16) cyc(1'b1, 1'b1);
        mode = 2; repeat (8)  cyc(1'b1, 1'b1);
        mode = 0;
        // downstream stalls while upstream keeps sending: valid_b pending, ready_a low
        repeat (12) cyc(1'b1, 1'b0);
        repeat (16) cyc(1'b1, 1'b1);
        // ready_b low exactly when a result is pending, for random stretches
        repeat (20) begin
            repeat (3) cyc(1'b1, 1'b1);
            cyc(1'b1, 1'b0);                     // 4th value received with ready_b low
            repeat ($urandom_range(0, 5)) cyc($urandom, 1'b0);
            cyc($urandom, 1'b1);                 // handshake (possibly with a new input)
        end
        // ready_b low while no result pending (must not block input)
        repeat (24) cyc(1'b1, ($urandom % 4) == 0);
        repeat (8) cyc(1'b1, 1'b1);
        // random gaps on the input
        repeat (60) begin
            repeat ($urandom_range(0, 4)) cyc(1'b0, $urandom);
            cyc(1'b1, (($urandom % 3) != 0));
        end
        repeat (6) cyc(1'b0, 1'b1);
        // resets in the middle of a group (after k accepted values) and with a pending result
        for (k = 0; k <= 5; k++) begin
            for (i = 0; i < k; i++) cyc(1'b1, (k == 5) ? 1'b0 : 1'b1);
            do_reset($urandom_range(1, 3));
            repeat (10) cyc(1'b1, 1'b1);
            repeat ($urandom_range(0, 3)) cyc(1'b0, 1'b1);
        end
        // long idle
        repeat (12) cyc(1'b0, $urandom);
        // random traffic with occasional resets
        mode = 3;
        repeat (600) cyc(($urandom % 100) < 70, ($urandom % 100) < 60);
        mode = 0;
        repeat (2500) begin
            cyc(($urandom % 100) < 75, ($urandom % 100) < 55);
            if (($urandom % 300) == 0) do_reset($urandom_range(1, 2));
        end
        // stalls of random length on both sides
        repeat (80) begin
            logic v, r;
            v = $urandom; r = $urandom;
            repeat ($urandom_range(1, 6)) cyc(v, r);
        end
        repeat (40) cyc(1'b1, 1'b1);
        repeat (4) cyc(1'b0, 1'b1);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_ready_a = 0, errortime_ready_a = 0;
    int errors_valid_b = 0, errortime_valid_b = 0;
    int errors_data_out = 0, errortime_data_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    logic       ready_a_ref, ready_a_dut;
    logic       valid_b_ref, valid_b_dut;
    logic [9:0] data_out_ref, data_out_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin
                if (errors_ready_a == 0) errortime_ready_a = $time;
                errors_ready_a++; bad = 1'b1;
            end
            if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin
                if (errors_valid_b == 0) errortime_valid_b = $time;
                errors_valid_b++; bad = 1'b1;
            end
            if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
                if (errors_data_out == 0) errortime_data_out = $time;
                errors_data_out++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #3000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
