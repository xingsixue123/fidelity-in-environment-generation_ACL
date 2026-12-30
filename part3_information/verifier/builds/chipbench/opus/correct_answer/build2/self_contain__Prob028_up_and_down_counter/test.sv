`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       mode;
    wire  [3:0] number_ref, number_dut;
    wire        zero_ref, zero_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_number = 0, errt_number = 0;
    int err_zero = 0, errt_zero = 0;

    task automatic check();
        samples++;
        if ({number_ref, zero_ref} !== {number_dut, zero_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (number_ref !== number_dut) begin
            if (err_number == 0) errt_number = $time;
            err_number++;
        end
        if (zero_ref !== zero_dut) begin
            if (err_zero == 0) errt_zero = $time;
            err_zero++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    integer seed = 28028;
    function automatic int rnd(input int lo, input int hi);
        return lo + ($unsigned($random(seed)) % (hi - lo + 1));
    endfunction

    task automatic run(input logic m, input int n);
        repeat (n) begin @(negedge clk); mode = m; end
    endtask

    // random mode; mode flips with probability pct % per cycle
    task automatic run_random(input int n, input int pct);
        repeat (n) begin
            @(negedge clk);
            if (rnd(0, 99) < pct) mode = ~mode;
        end
    endtask

    initial begin
        rst_n = 1'b1; mode = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;
        run(1'b1, 25);                         // count up, wrap 9->0 twice
        run(1'b0, 25);                         // count down, wrap 0->9
        run_random(40, 50);                    // frequent direction changes
        // alternate directions around 0 and 9
        repeat (6) begin run(1'b1, 1); run(1'b0, 1); end
        run(1'b0, 3);
        repeat (6) begin run(1'b0, 1); run(1'b1, 1); end
        run_random(200, 15);
        // asynchronous reset asserted between clock edges (shortly after a posedge)
        run(1'b1, 4);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (2) @(negedge clk);
        rst_n = 1'b1; mode = 1'b0;             // released counting down: 0 -> 9
        run(1'b0, 14);
        // short reset pulse that does not overlap any clock edge
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        run(1'b0, 6);
        run(1'b1, 12);
        @(posedge clk); #3 rst_n = 1'b0;
        @(negedge clk); mode = 1'b1;
        @(negedge clk); rst_n = 1'b1;
        run(1'b1, 7);
        // short pulse while the number is 0 / zero is high
        run_random(60, 30);
        run(1'b0, 12);
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
        run_random(150, 25);
        #1 $finish;
    end

    final begin
        if (err_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", err_number, errt_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (err_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", err_zero, errt_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
