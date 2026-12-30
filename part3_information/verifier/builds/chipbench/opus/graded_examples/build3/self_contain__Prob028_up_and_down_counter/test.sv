`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input         clk,
    output logic  rst_n,
    output logic  mode
);
    // Clock: rising edges at 5+10k, falling edges at 10k; samples at edge-1.
    // mode changes at posedge+2; rst_n changes at posedge+{1,2,3,6,7,8}:
    // never on a clock edge and never at a sample point.
    function automatic int safe_ofs();
        int r;
        r = $urandom_range(0, 5);
        return (r < 3) ? r + 1 : r + 3;
    endfunction

    task automatic drive(input logic m);   // mode for the next rising edge
        @(posedge clk);
        #2 mode = m;
    endtask

    task automatic pulse_reset();   // async pulse with no rising edge while low
        @(posedge clk);
        #($urandom_range(1, 3)) rst_n = 1'b0;
        #5 rst_n = 1'b1;
    endtask

    int i;
    initial begin
        rst_n = 1'b1; mode = 1'b1;  // power-up: state undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #20 rst_n = 1'b1;           // release mid-phase (t=22): first rising edge with rst_n high is t=25
        repeat (25) drive(1'b1);    // count up: wraps 9 -> 0 twice
        repeat (25) drive(1'b0);    // count down: wraps 0 -> 9 twice
        repeat (20) drive(~mode);   // alternate every cycle
        // up to 9, then switch to down / up around the wrap points
        repeat (4) drive(1'b1);
        repeat (3) drive(1'b0);
        repeat (12) drive(1'b1);
        repeat (2) drive(1'b0);
        repeat (2) drive(1'b1);
        // reset while counting down from 0 (first edge after release is a down count)
        mode = 1'b0;
        pulse_reset();
        repeat (13) drive(1'b0);
        pulse_reset();              // async reset mid-count
        repeat (7) drive(1'b1);
        @(posedge clk);
        #7 rst_n = 1'b0;            // reset held over a few edges
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (6) drive(1'b1);
        // random operation with random resets
        repeat (2000) begin
            if ($urandom_range(0, 3) == 0) drive($urandom);   // frequent mode changes
            else drive(mode);                                 // and longer runs
            if ($urandom_range(0, 69) == 0) begin
                if ($urandom_range(0, 2) == 0) begin
                    @(posedge clk);
                    #(safe_ofs()) rst_n = 1'b0;
                    repeat ($urandom_range(1, 3)) @(posedge clk);
                    #(safe_ofs()) rst_n = 1'b1;
                end else pulse_reset();
            end
        end
        repeat (5) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_number = 0, errortime_number = 0;
    int errors_zero = 0, errortime_zero = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic       mode;
    logic [3:0] number_ref, number_dut;
    logic       zero_ref, zero_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .mode(mode));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if ({number_ref, zero_ref} !== ({number_ref, zero_ref} ^ {number_dut, zero_dut} ^ {number_ref, zero_ref})) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
                if (errors_number == 0) errortime_number = $time;
                errors_number++;
            end
            if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
                if (errors_zero == 0) errortime_zero = $time;
                errors_zero++;
            end
            #5;
        end
    end

    final begin
        if (errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_number, errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
