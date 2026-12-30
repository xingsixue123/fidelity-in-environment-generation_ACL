`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       set;
    logic [3:0] set_num;
    wire        zero_ref, zero_dut;
    wire  [3:0] number_ref, number_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num),
                     .zero(zero_ref), .number(number_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num),
                           .zero(zero_dut), .number(number_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_zero = 0, errt_zero = 0;
    int err_number = 0, errt_number = 0;

    task automatic check();
        samples++;
        if ({zero_ref, number_ref} !== {zero_dut, number_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (zero_ref !== zero_dut) begin
            if (err_zero == 0) errt_zero = $time;
            err_zero++;
        end
        if (number_ref !== number_dut) begin
            if (err_number == 0) errt_number = $time;
            err_number++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 27027;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    // n cycles; set asserted with probability pct %, random set_num
    task automatic run_random(input int n, input int pct);
        repeat (n) begin
            @(negedge clk);
            set     = (rnd(0, 99) < pct);
            set_num = rnd(0, 15);
        end
    endtask

    task automatic do_set(input logic [3:0] v);
        @(negedge clk);
        set = 1'b1; set_num = v;
    endtask

    task automatic idle(input int n);
        repeat (n) begin
            @(negedge clk);
            set = 1'b0; set_num = rnd(0, 15);
        end
    endtask

    initial begin
        rst_n = 1'b1; set = 1'b0; set_num = 4'd0;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        idle(40);                              // free counting, wraps 0..F twice
        // single set pulses, including 0 and F
        do_set(4'd5);  idle(6);
        do_set(4'd0);  idle(4);
        do_set(4'hF);  idle(4);
        do_set(4'hE);  idle(20);
        // back-to-back sets
        do_set(4'd3); do_set(4'd9); do_set(4'd0); do_set(4'd0); do_set(4'hF); do_set(4'd1); idle(5);
        repeat (6) do_set(4'd0);  idle(3);     // keep loading 0
        repeat (5) do_set(4'hF);  idle(3);
        run_random(150, 25);
        run_random(80, 70);
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        idle(3);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        idle(20);
        // reset released while set is active
        do_set(4'd7);
        @(posedge clk); #3 rst_n = 1'b0;
        @(negedge clk); set = 1'b1; set_num = 4'hA;
        @(negedge clk); rst_n = 1'b1;          // released with set=1 -> internal count loads A
        idle(8);
        run_random(60, 30);
        // short reset pulse that does not overlap any clock edge
        idle(2);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        idle(10);
        do_set(4'd4); idle(1);
        @(posedge clk); #2 rst_n = 1'b0; #1 rst_n = 1'b1;   // short pulse right after a set
        idle(6);
        // reset during set activity
        run_random(20, 50);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        run_random(120, 20);
        #1 $finish;
    end

    final begin
        if (err_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", err_zero, errt_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (err_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", err_number, errt_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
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
