`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst,
    output logic signed_div_i,
    output logic [31:0] opdata1_i,
    output logic [31:0] opdata2_i,
    output logic start_i,
    output logic annul_i
);
    initial begin
        signed_div_i = 1'b0;
        opdata1_i = 32'b0;
        opdata2_i = 32'b0;
        start_i = 1'b0;
        annul_i = 1'b0;
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (500) begin
            @(posedge clk);
            signed_div_i = $urandom_range(0, 1);
            opdata1_i = $urandom();
            opdata2_i = $urandom();
            start_i = $urandom_range(0, 1);
            annul_i = $urandom_range(0, 1);
        end
        rst = 1'b1;
        @(posedge clk);
        rst = 1'b0;
        repeat (50) begin
            @(posedge clk);
            signed_div_i = $urandom_range(0, 1);
            opdata1_i = $urandom();
            opdata2_i = $urandom();
            start_i = $urandom_range(0, 1);
            annul_i = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;


    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    logic [63:0] result_o;
    logic ready_o;
    logic [63:0] result_o_ref;
    logic ready_o_ref;
    logic [63:0] result_o_dut;
    logic ready_o_dut;


    stimulus_gen stim1 (
        .clk,
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i)

    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(result_o_ref === result_o_dut && ready_o_ref === ready_o_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
