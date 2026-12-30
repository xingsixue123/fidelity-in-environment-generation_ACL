`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [3:0] mul_a,
    output logic [3:0] mul_b
);
    initial begin
        mul_a = 4'b0;
        mul_b = 4'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            mul_a = $urandom_range(0, 15);
            mul_b = $urandom_range(0, 15);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            mul_a = $urandom_range(0, 15);
            mul_b = $urandom_range(0, 15);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic [3:0] mul_a;
    logic [3:0] mul_b;
    logic [7:0] mul_out;
    logic [7:0] mul_out_ref;
    logic [7:0] mul_out_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(mul_out_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(mul_out_ref === mul_out_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
