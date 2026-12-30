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

    task automatic bits(input logic [15:0] v, input int n);   // send v[n-1] first
        for (int i = n - 1; i >= 0; i--) @(posedge clk) data <= v[i];
    endtask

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
        bits(16'b10110111, 8);
        bits(16'b0000, 4);
        bits(16'b1011011, 7);
        bits(16'b10101011, 8);
        bits(16'b1001011, 7);
        bits(16'b111011, 6);
        bits(16'b10100, 5);
        repeat (500) begin
            case ($urandom % 3)
                0: bits(16'b1011, 4);
                1: bits(16'b011, 3);
                default: bits(16'($urandom), 1 + $urandom % 6);
            endcase
        end
        bits(16'b101, 3);
        #3 rst = 1'b0;
        bits(16'b1, 1);
        #3 rst = 1'b1;
        bits(16'b1011, 4);
        bits(16'b0, 1);
        bits(16'b1011, 4);
        #3 rst = 1'b0;                       // reset while flag is about to rise / is high
        bits(16'b0, 1);
        #3 rst = 1'b1;
        repeat (200) bits(16'($urandom), 4);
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
