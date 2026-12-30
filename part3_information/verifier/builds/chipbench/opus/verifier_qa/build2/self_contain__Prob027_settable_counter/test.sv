`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic set;
    logic [3:0] set_num;
    wire zero_ref;
    wire zero_dut;
    wire [3:0] number_ref;
    wire [3:0] number_dut;

    task automatic traffic(input int n, input int ps);
        repeat (n) @(posedge clk) begin
            set <= ($urandom_range(0, 99) < ps);
            set_num <= ($urandom_range(0, 3) == 0) ? 4'd0 : 4'($urandom);
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_ref),
        .number(number_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_dut),
        .number(number_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_zero = 0;
    int errortime_zero = 0;
    int errors_number = 0;
    int errortime_number = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
            if (errors_zero == 0) errortime_zero = $time;
            errors_zero++;
            mm = 1;
        end
        if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin
            if (errors_number == 0) errortime_number = $time;
            errors_number++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; set = 0; set_num = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin set <= 1; set_num <= 4'd5; end
        @(posedge clk) begin set <= 0; end
        #2 rst_n = 1;
        repeat (40) @(posedge clk);
        traffic(300, 20);
        traffic(100, 60);
        // asynchronous reset in mid-run
        @(posedge clk) set <= 0;
        #2 rst_n = 0;
        repeat (2) @(posedge clk) begin set <= $urandom; set_num <= $urandom; end
        @(posedge clk) set <= 0;
        #2 rst_n = 1;
        traffic(200, 15);
        @(posedge clk) begin set <= 1; set_num <= 4'd9; end
        #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        traffic(100, 15);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_number, errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
