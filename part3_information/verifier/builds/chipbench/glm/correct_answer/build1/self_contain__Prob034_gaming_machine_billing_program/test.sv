`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    wire [9:0] ref_remain;
    wire [9:0] cand_remain;
    wire  ref_yellow;
    wire  cand_yellow;
    wire  ref_red;
    wire  cand_red;

    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(ref_remain),
        .yellow(ref_yellow),
        .red(ref_red)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(cand_remain),
        .yellow(cand_yellow),
        .red(cand_red)
    );

    initial rst_n = 1'b0;
    initial money = '0;
    initial set = '0;
    initial boost = '0;

    task automatic randomize_inputs(input integer step);
        begin
            money = $urandom % (2 ** (9 + 1));
            set = $urandom & 1;
            boost = $urandom & 1;
        end
    endtask

    always @(posedge clk) begin
        #9;
        samples = samples + 1;
        if (ref_remain !== cand_remain || ref_yellow !== cand_yellow || ref_red !== cand_red) errors = errors + 1;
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
