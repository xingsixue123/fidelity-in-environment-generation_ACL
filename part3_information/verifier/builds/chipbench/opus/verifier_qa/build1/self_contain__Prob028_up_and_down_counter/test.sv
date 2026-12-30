`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_number = 0;
    int errortime_number = 0;
    int errors_zero = 0;
    int errortime_zero = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic mode;
    logic [3:0] number_ref;
    logic [3:0] number_dut;
    logic zero_ref;
    logic zero_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut) );

    wire tb_match = (number_ref === (number_ref ^ number_dut ^ number_ref)) && (zero_ref === (zero_ref ^ zero_dut ^ zero_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(number_ref === (number_ref ^ number_dut ^ number_ref))) begin
            if (errors_number == 0) errortime_number = $time;
            errors_number++;
        end
        if (!(zero_ref === (zero_ref ^ zero_dut ^ zero_ref))) begin
            if (errors_zero == 0) errortime_zero = $time;
            errors_zero++;
        end
    end

    initial begin
        rst_n <= 1'b0; mode <= 1'b1;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (25) @(posedge clk);
        @(posedge clk) mode <= 1'b0;
        repeat (25) @(posedge clk);
        repeat (600) @(posedge clk) if ($urandom % 6 == 0) mode <= ~mode;
        #3 rst_n = 1'b0;
        @(posedge clk) mode <= 1'b0;
        #3 rst_n = 1'b1;
        repeat (300) @(posedge clk) mode <= $urandom;
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", errors_number, errortime_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");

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
