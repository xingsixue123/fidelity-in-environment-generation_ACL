`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [9:0] money,
    output logic set,
    output logic boost,
    input wire [9:0] remain,
    input wire yellow,
    input wire red
);
    initial begin
        rst_n <= 0; money <= 0; set <= 0; boost <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (700) @(posedge clk) begin set <= ($urandom & 15) == 0; boost <= $urandom & 1; money <= $urandom & 1023; end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [9:0] money;
     logic set;
     logic boost;
     wire [9:0] remain_ref;
     wire [9:0] remain_dut;
     wire yellow_ref;
     wire yellow_dut;
     wire red_ref;
     wire red_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (remain_ref === remain_dut) && (yellow_ref === yellow_dut) && (red_ref === red_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut)
    );

    always @(posedge clk, negedge clk, negedge rst_n) begin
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
