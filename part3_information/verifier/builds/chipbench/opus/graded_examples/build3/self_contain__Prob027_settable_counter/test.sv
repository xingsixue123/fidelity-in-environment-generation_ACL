`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input             clk,
    output logic      rst_n,
    output logic      set,
    output logic [3:0] set_num
);
    // Clock: rising edges at 5+10k, falling edges at 10k; samples at edge-1.
    // set/set_num change at posedge+2; rst_n changes at posedge+{1,2,3,6,7,8}:
    // never on a clock edge and never at a sample point.
    function automatic int safe_ofs();
        int r;
        r = $urandom_range(0, 5);
        return (r < 3) ? r + 1 : r + 3;
    endfunction

    task automatic drive(input logic s, input logic [3:0] v);  // next cycle's inputs
        @(posedge clk);
        #2 set = s; set_num = v;
    endtask

    task automatic pulse_reset();   // async pulse with no rising edge while low (posedge+1..+8)
        @(posedge clk);
        #($urandom_range(1, 3)) rst_n = 1'b0;
        #5 rst_n = 1'b1;
    endtask

    int i;
    initial begin
        rst_n = 1'b1; set = 1'b0; set_num = 4'd0;   // power-up: state undefined until the first reset
        #2  rst_n = 1'b0;           // asynchronous assertion between clock edges
        #20 rst_n = 1'b1;           // release mid-phase (t=22): first rising edge with rst_n high is t=25
        // free counting: two full wraps
        repeat (36) drive(1'b0, $urandom);
        // single-cycle sets with every value (incl. 0 and F)
        for (i = 0; i < 16; i++) begin
            drive(1'b1, i[3:0]);
            repeat (i % 4) drive(1'b0, $urandom);
        end
        // set held for several cycles (same and changing values)
        repeat (4) drive(1'b1, 4'd7);
        repeat (3) drive(1'b0, 4'd7);
        repeat (5) drive(1'b1, $urandom);
        repeat (3) drive(1'b1, 4'd0);
        repeat (2) drive(1'b0, 4'd0);
        drive(1'b1, 4'hF);          // F -> wraps to 0 next
        repeat (3) drive(1'b0, 4'hF);
        drive(1'b1, 4'hE);
        repeat (20) drive(1'b0, $urandom);
        // async reset pulse mid-count (between two edges), set active around it
        pulse_reset();
        repeat (5) drive(1'b0, $urandom);
        drive(1'b1, 4'h9);
        pulse_reset();              // reset right after a set was taken; set stays high,
        drive(1'b1, 4'h3);          // so set_num=9 is loaded at the first edge after release
        repeat (6) drive(1'b0, $urandom);
        @(posedge clk);
        #7 rst_n = 1'b0;            // reset held over a few edges, with set active
        set = 1'b1; set_num = 4'hA;
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (4) drive(1'b0, $urandom);
        // random operation with random resets
        repeat (1500) begin
            drive(($urandom_range(0, 9) < 3), $urandom);
            if ($urandom_range(0, 59) == 0) begin
                if ($urandom_range(0, 2) == 0) begin
                    @(posedge clk);
                    #(safe_ofs()) rst_n = 1'b0;
                    repeat ($urandom_range(1, 3)) @(posedge clk);
                    #(safe_ofs()) rst_n = 1'b1;
                end else pulse_reset();
            end
        end
        repeat (40) drive(1'b0, $urandom);  // long free run: wraps
        repeat (5) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_zero = 0, errortime_zero = 0;
    int errors_number = 0, errortime_number = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic       set;
    logic [3:0] set_num;
    logic       zero_ref, zero_dut;
    logic [3:0] number_ref, number_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if ({zero_ref, number_ref} !== ({zero_ref, number_ref} ^ {zero_dut, number_dut} ^ {zero_ref, number_ref})) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
                if (errors_zero == 0) errortime_zero = $time;
                errors_zero++;
            end
            if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
                if (errors_number == 0) errortime_number = $time;
                errors_number++;
            end
            #5;
        end
    end

    final begin
        if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_number, errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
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
