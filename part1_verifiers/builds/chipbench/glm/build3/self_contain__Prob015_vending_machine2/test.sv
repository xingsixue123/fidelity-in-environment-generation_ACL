`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst,
    output logic d1,
    output logic d2,
    output logic sel
);
    initial begin
        d1 = 1'b0;
        d2 = 1'b0;
        sel = 1'b0;
        rst = 1'b0;
        @(posedge clk);
        rst = 1'b1;
        repeat (400) begin
            @(posedge clk);
            d1 = $urandom_range(0, 1);
            d2 = $urandom_range(0, 1);
            sel = $urandom_range(0, 1);
        end
        rst = 1'b0;
        @(posedge clk);
        rst = 1'b1;
        repeat (50) begin
            @(posedge clk);
            d1 = $urandom_range(0, 1);
            d2 = $urandom_range(0, 1);
            sel = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;


    logic d1;
    logic d2;
    logic sel;
    logic out1;
    logic out2;
    logic out3;
    logic out1_ref;
    logic out2_ref;
    logic out3_ref;
    logic out1_dut;
    logic out2_dut;
    logic out3_dut;


    stimulus_gen stim1 (
        .clk,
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(out1_ref === out1_dut && out2_ref === out2_dut && out3_ref === out3_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
