`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [1:0] d0,
    output logic [1:0] d1,
    output logic [1:0] d2,
    output logic [1:0] d3,
    output logic [1:0] sel
);
    initial begin
        d0 = 2'b0;
        d1 = 2'b0;
        d2 = 2'b0;
        d3 = 2'b0;
        sel = 2'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            d0 = $urandom_range(0, 3);
            d1 = $urandom_range(0, 3);
            d2 = $urandom_range(0, 3);
            d3 = $urandom_range(0, 3);
            sel = $urandom_range(0, 3);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            d0 = $urandom_range(0, 3);
            d1 = $urandom_range(0, 3);
            d2 = $urandom_range(0, 3);
            d3 = $urandom_range(0, 3);
            sel = $urandom_range(0, 3);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    logic [1:0] mux_out;
    logic [1:0] mux_out_ref;
    logic [1:0] mux_out_dut;


    stimulus_gen stim1 (
        .clk,
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel)

    );

    RefModule good1 (
        .clk(clk),
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(mux_out_ref === mux_out_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
