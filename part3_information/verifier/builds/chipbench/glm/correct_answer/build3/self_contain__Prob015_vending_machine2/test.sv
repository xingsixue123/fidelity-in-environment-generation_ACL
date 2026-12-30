`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic d1,
    output logic d2,
    output logic sel,
    input wire out1,
    input wire out2,
    input wire out3
);
    initial begin
        rst <= 0; d1 <= 0; d2 <= 0; sel <= 0; @(posedge clk); #1 rst <= 1;
        repeat (500) begin
            @(posedge clk); d1 <= $urandom & 1; d2 <= $urandom & 1; sel <= $urandom & 1;
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst;
     logic d1;
     logic d2;
     logic sel;
     wire out1_ref;
     wire out1_dut;
     wire out2_ref;
     wire out2_dut;
     wire out3_ref;
     wire out3_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (out1_ref === out1_dut) && (out2_ref === out2_dut) && (out3_ref === out3_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel)
    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut)
    );

    always @(posedge clk, negedge clk, negedge rst) begin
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
