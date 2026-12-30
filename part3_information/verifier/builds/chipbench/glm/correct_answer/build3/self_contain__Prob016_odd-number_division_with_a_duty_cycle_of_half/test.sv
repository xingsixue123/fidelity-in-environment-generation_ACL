`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk_in,
    output logic rst,
    input wire clk_out7
);
    initial begin
        rst <= 0; repeat (3) @(posedge clk_in); #1 rst <= 1; repeat (300) @(posedge clk_in);
        #1;
    end
endmodule

module tb;
    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;
     logic rst;
     wire clk_out7_ref;
     wire clk_out7_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (clk_out7_ref === clk_out7_dut);
    stimulus_gen stim1 (
        .clk_in(clk_in),
        .rst(rst)
    );

    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref)
    );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut)
    );

    always @(posedge clk_in, negedge clk_in, negedge rst) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
