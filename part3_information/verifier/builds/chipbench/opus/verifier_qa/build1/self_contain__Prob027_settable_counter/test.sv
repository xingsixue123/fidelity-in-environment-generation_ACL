`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_zero = 0;
    int errortime_zero = 0;
    int errors_number = 0;
    int errortime_number = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic set;
    logic [3:0] set_num;
    logic zero_ref;
    logic zero_dut;
    logic [3:0] number_ref;
    logic [3:0] number_dut;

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

    wire tb_match = (zero_ref === (zero_ref ^ zero_dut ^ zero_ref)) && (number_ref === (number_ref ^ number_dut ^ number_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(zero_ref === (zero_ref ^ zero_dut ^ zero_ref))) begin
            if (errors_zero == 0) errortime_zero = $time;
            errors_zero++;
        end
        if (!(number_ref === (number_ref ^ number_dut ^ number_ref))) begin
            if (errors_number == 0) errortime_number = $time;
            errors_number++;
        end
    end

    initial begin
        rst_n <= 1'b0; set <= 1'b0; set_num <= 4'd0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd9; end
        @(posedge clk) begin set <= 1'b0; end
        repeat (10) @(posedge clk);
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd0; end
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd15; end
        @(posedge clk) begin set <= 1'b0; end
        repeat (5) @(posedge clk);
        repeat (500) @(posedge clk) begin set <= ($urandom % 5 == 0); set_num <= $urandom; end
        @(posedge clk) set <= 1'b0;
        repeat (3) @(posedge clk);
        #3 rst_n = 1'b0;
        @(posedge clk) begin set <= 1'b1; set_num <= 4'd7; end
        #3 rst_n = 1'b1;
        @(posedge clk) set <= 1'b0;
        repeat (300) @(posedge clk) begin set <= ($urandom % 6 == 0); set_num <= $urandom; end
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
