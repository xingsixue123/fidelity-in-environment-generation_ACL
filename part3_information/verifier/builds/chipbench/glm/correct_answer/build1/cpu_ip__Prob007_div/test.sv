`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic start_i;
    logic annul_i;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [63:0] ref_result_o;
    wire [63:0] cand_result_o;
    wire  ref_ready_o;
    wire  cand_ready_o;

    RefModule reference (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(ref_result_o),
        .ready_o(ref_ready_o)
    );

    TopModule candidate (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(cand_result_o),
        .ready_o(cand_ready_o)
    );

    initial rst = 1'b1;
    initial signed_div_i = '0;
    initial opdata1_i = '0;
    initial opdata2_i = '0;
    initial start_i = '0;
    initial annul_i = '0;

    task automatic randomize_inputs(input integer step);
        begin
            signed_div_i = $urandom & 1;
            opdata1_i = $urandom % (2 ** (31 + 1));
            opdata2_i = $urandom % (2 ** (31 + 1));
            start_i = $urandom & 1;
            annul_i = $urandom & 1;
        start_i = (cycle % 121 < 82);
        annul_i = (cycle % 97 == 96);
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_result_o !== cand_result_o || ref_ready_o !== cand_ready_o) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst = 1'b0;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst = 1'b1;
            if (cycle % 97 == 0 && cycle != 0) rst = 1'b0;
            #(10 - 2);
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
