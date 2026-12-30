`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_flag = 0;
    int errortime_flag = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic data;
    logic flag_ref;
    logic flag_dut;

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    wire tb_match = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(flag_ref === (flag_ref ^ flag_dut ^ flag_ref))) begin
            if (errors_flag == 0) errortime_flag = $time;
            errors_flag++;
        end
    end

    initial begin
        rst <= 1'b0; data <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst = 1'b1;
        repeat (4) @(posedge clk) data <= 1'b1;
        repeat (2) @(posedge clk) data <= 1'b0;
        repeat (9) @(posedge clk) data <= 1'b1;
        repeat (300) @(posedge clk) data <= ($urandom % 3 != 0);
        repeat (300) @(posedge clk) data <= $urandom;
        repeat (4) @(posedge clk) data <= 1'b1;
        #3 rst = 1'b0;                       // reset while in S4
        @(posedge clk) data <= 1'b1;
        #3 rst = 1'b1;
        repeat (300) @(posedge clk) data <= ($urandom % 4 != 0);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors_flag, errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
