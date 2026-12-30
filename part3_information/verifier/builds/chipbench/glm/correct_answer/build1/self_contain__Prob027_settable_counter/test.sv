`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic set;
    logic [3:0] set_num;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire  ref_zero;
    wire  cand_zero;
    wire [3:0] ref_number;
    wire [3:0] cand_number;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(ref_zero),
        .number(ref_number)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(cand_zero),
        .number(cand_number)
    );

    initial rst_n = 1'b0;
    initial set = '0;
    initial set_num = '0;

    task automatic randomize_inputs(input integer step);
        begin
            set = $urandom & 1;
            set_num = $urandom % (2 ** (3 + 1));
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_zero !== cand_zero || ref_number !== cand_number) errors = errors + 1;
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
