`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge. Outputs are compared 1 ps before every clock edge.
// The reset type is not specified: reset is asserted right after a negedge, held for >= 2 posedges and
// released at a negedge; outputs are not compared from the assertion until after the first posedge
// inside reset. ready_a is not compared while rst_n is low. data_out is not compared after a reset
// until the first input has been received.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    wire        ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    wire  [9:0] data_out_ref, data_out_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_ready_a = 0, errt_ready_a = 0;
    int err_valid_b = 0, errt_valid_b = 0;
    int err_data_out = 0, errt_data_out = 0;

    logic chk_en = 1'b0;    // 0 from reset assertion until after the first posedge inside reset
    logic chk_data = 1'b0;  // 0 after reset until the first input has been received

    task automatic check();
        logic bad;
        bad = 1'b0;
        samples++;
        if (rst_n === 1'b1 && ready_a_ref !== ready_a_dut) begin   // ready_a not checked while reset is low
            bad = 1'b1; if (err_ready_a == 0) errt_ready_a = $time; err_ready_a++;
        end
        if (valid_b_ref !== valid_b_dut) begin
            bad = 1'b1; if (err_valid_b == 0) errt_valid_b = $time; err_valid_b++;
        end
        if (chk_data && data_out_ref !== data_out_dut) begin
            bad = 1'b1; if (err_data_out == 0) errt_data_out = $time; err_data_out++;
        end
        if (bad) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        #4;
        forever begin if (chk_en) check(); #5; end
    end

    // data_out is compared from the first received input after a reset on
    always @(posedge clk) if (rst_n === 1'b1 && valid_a === 1'b1 && ready_a_ref === 1'b1) chk_data <= 1'b1;

    // reset-type-agnostic reset: called right after a negedge
    task automatic do_reset(input int nedges);
        rst_n = 1'b0; chk_en = 1'b0; chk_data = 1'b0;
        valid_a = 1'b0; data_in = 8'd0; ready_b = $urandom_range(0, 1);
        @(posedge clk); #1 chk_en = 1'b1;
        repeat (nedges - 1) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;
    endtask

    function automatic logic [7:0] rnd_data();
        int r;
        r = $urandom_range(0, 9);
        if (r == 0) return 8'hFF;
        if (r == 1) return 8'h00;
        return 8'($urandom);
    endfunction

    // n cycles: valid_a with probability pv %, ready_b with probability pr %
    task automatic drive(input int n, input int pv, input int pr);
        repeat (n) begin
            valid_a = ($urandom_range(0, 99) < pv);
            ready_b = ($urandom_range(0, 99) < pr);
            data_in = rnd_data();
            @(negedge clk);
        end
    endtask

    // keep valid_a high (data changing every cycle) until the reference shows valid_b,
    // then hold ready_b low for 'stall' cycles (valid_a stays high, data keeps changing)
    task automatic stall_at_output(input int stall, input logic va_during);
        ready_b = 1'b0;
        for (int k = 0; k < 12 && valid_b_ref !== 1'b1; k++) begin
            valid_a = 1'b1; data_in = rnd_data(); @(negedge clk);
        end
        repeat (stall) begin
            valid_a = va_during; data_in = rnd_data(); @(negedge clk);
        end
    endtask

    int seed = 7007;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b0; valid_a = 1'b0; ready_b = 1'b0; data_in = 8'd0;
        @(posedge clk); #1 chk_en = 1'b1;
        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // full speed, both sides ready: no bubbles
        drive(41, 100, 100);
        // max values (1020) and zeros
        repeat (8) begin valid_a = 1'b1; ready_b = 1'b1; data_in = 8'hFF; @(negedge clk); end
        repeat (4) begin valid_a = 1'b1; ready_b = 1'b1; data_in = 8'h00; @(negedge clk); end
        // downstream not ready while no output is pending: must not stall the input
        drive(30, 100, 0);
        drive(10, 100, 100);
        // backpressure exactly when valid_b rises, for several cycles, input valid kept high
        stall_at_output(5, 1'b1);
        ready_b = 1'b1; valid_a = 1'b1; data_in = rnd_data(); @(negedge clk);   // transfer + new input
        drive(3, 100, 100);
        stall_at_output(1, 1'b1);
        drive(6, 100, 100);
        stall_at_output(3, 1'b0);
        valid_a = 1'b0; ready_b = 1'b1; @(negedge clk);                       // transfer, no input
        drive(4, 0, 50);                                                       // idle: data_out holds
        drive(9, 100, 100);
        stall_at_output(0, 1'b1);
        ready_b = 1'b1; valid_a = 1'b0; @(negedge clk);
        drive(2, 0, 100);
        // random traffic with various densities
        drive(400, 70, 70);
        drive(300, 30, 80);
        drive(300, 90, 30);
        drive(200, 100, 50);
        drive(200, 50, 100);
        drive(200, 20, 20);
        for (int i = 0; i < 25; i++) begin
            stall_at_output($urandom_range(0, 6), $urandom_range(0, 1));
            drive($urandom_range(1, 6), 80, 100);
        end

        // reset in the middle of a partially received group
        drive(1, 0, 100);
        drive(2, 100, 100);
        do_reset(2);
        drive(1, 0, 100);
        drive(60, 75, 75);
        // reset while an output is stalled (valid_b=1, ready_b=0)
        stall_at_output(3, 1'b1);
        do_reset(3);
        drive(80, 75, 75);
        // reset after 3 inputs, released with valid_a high
        drive(1, 0, 100);
        drive(3, 100, 100);
        rst_n = 1'b0; chk_en = 1'b0; chk_data = 1'b0; valid_a = 1'b0;
        @(posedge clk); #1 chk_en = 1'b1;
        @(posedge clk); @(negedge clk);
        rst_n = 1'b1; valid_a = 1'b1; ready_b = 1'b1; data_in = rnd_data();
        @(negedge clk);
        drive(150, 80, 60);
        drive(40, 100, 100);
        drive(4, 0, 100);
        #1 $finish;
    end

    final begin
        if (err_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", err_ready_a, errt_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (err_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", err_valid_b, errt_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", err_data_out, errt_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
