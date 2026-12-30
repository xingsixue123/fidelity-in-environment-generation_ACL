`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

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

    int clocks = 0;
    int errors = 0;
    int errors_out_c = 0;
    int errortime_out_c = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin
            if (errors_out_c == 0) errortime_out_c = $time;
            errors_out_c++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        for (int op = 0; op < 4; op++) begin
            for (int k = 0; k < 16; k++) @(posedge clk) begin
                in_operation <= op[1:0];
                in_A <= {k[3:0], k[3:0]} ^ 8'h5A; in_B <= {k[1:0], k[3:0], k[3:2]};
            end
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'hFF; in_B <= 8'hFF; end
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'h00; in_B <= 8'h00; end
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'hFF; in_B <= 8'h01; end
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'h00; in_B <= 8'hFF; end
            @(posedge clk) begin in_operation <= op[1:0]; in_A <= 8'h80; in_B <= 8'h80; end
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

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
