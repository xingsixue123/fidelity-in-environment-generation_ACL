`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [7:0] ref_mul_out;
    wire [7:0] cand_mul_out;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(ref_mul_out)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(cand_mul_out)
    );

    initial rst_n = 1'b0;
    initial mul_a = '0;
    initial mul_b = '0;

    task automatic randomize_inputs(input integer step);
        begin
            mul_a = $urandom % (2 ** (3 + 1));
            mul_b = $urandom % (2 ** (3 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_mul_out !== cand_mul_out) errors = errors + 1;
    end

    initial begin
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            @(posedge clk);
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst_n = 1'b0;
            if (cycle % 97 == 0 && cycle != 0) rst_n = 1'b1;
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
