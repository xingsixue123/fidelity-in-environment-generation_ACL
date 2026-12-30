`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] A,
    output logic [7:0] B,
    output logic vld_in
);
    initial begin
        A = 8'b0;
        B = 8'b0;
        vld_in = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            A = $urandom_range(0, 255);
            B = $urandom_range(0, 255);
            vld_in = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            A = $urandom_range(0, 255);
            B = $urandom_range(0, 255);
            vld_in = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    logic [15:0] lcm_out;
    logic [7:0] mcd_out;
    logic vld_out;
    logic [15:0] lcm_out_ref;
    logic [7:0] mcd_out_ref;
    logic vld_out_ref;
    logic [15:0] lcm_out_dut;
    logic [7:0] mcd_out_dut;
    logic vld_out_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(lcm_out_ref === lcm_out_dut && mcd_out_ref === mcd_out_dut && vld_out_ref === vld_out_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
