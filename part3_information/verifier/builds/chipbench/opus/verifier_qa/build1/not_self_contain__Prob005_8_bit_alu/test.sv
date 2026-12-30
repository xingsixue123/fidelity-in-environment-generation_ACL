`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_out_c = 0;
    int errortime_out_c = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c_ref;
    logic [7:0] out_c_dut;

    RefModule good1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref) );

    TopModule top_module1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut) );

    wire tb_match = (out_c_ref === (out_c_ref ^ out_c_dut ^ out_c_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(out_c_ref === (out_c_ref ^ out_c_dut ^ out_c_ref))) begin
            if (errors_out_c == 0) errortime_out_c = $time;
            errors_out_c++;
        end
    end

    initial begin
        in_A <= 8'd0; in_B <= 8'd0; in_operation <= 2'd0;
        for (int op = 0; op < 4; op++) begin
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'b10101100; in_B <= 8'b00111010; end
            @(posedge clk) begin in_A <= 8'hff; in_B <= 8'h01; end
            @(posedge clk) begin in_A <= 8'h00; in_B <= 8'hff; end
            @(posedge clk) begin in_A <= 8'h80; in_B <= 8'h80; end
            @(posedge clk) begin in_A <= 8'h00; in_B <= 8'h00; end
            @(posedge clk) begin in_A <= 8'h37; in_B <= 8'h37; end
        end
        repeat (2000) @(posedge clk) begin in_A <= $urandom; in_B <= $urandom; in_operation <= $urandom; end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errors_out_c, errortime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");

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
