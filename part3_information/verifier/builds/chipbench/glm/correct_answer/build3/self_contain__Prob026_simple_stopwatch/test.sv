`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    input wire [5:0] second,
    input wire [5:0] minute
);
    initial begin
        rst_n <= 0; repeat (3) @(posedge clk); #1 rst_n <= 1; repeat (400) @(posedge clk);
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     wire [5:0] second_ref;
     wire [5:0] second_dut;
     wire [5:0] minute_ref;
     wire [5:0] minute_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (second_ref === second_dut) && (minute_ref === minute_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut)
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
