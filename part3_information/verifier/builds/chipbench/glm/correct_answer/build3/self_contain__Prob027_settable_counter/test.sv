`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic set,
    output logic [3:0] set_num,
    input wire zero,
    input wire [3:0] number
);
    initial begin
        rst_n <= 0; set <= 0; set_num <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (500) @(posedge clk) begin set <= ($urandom & 7) == 0; set_num <= $urandom; end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic set;
     logic [3:0] set_num;
     wire zero_ref;
     wire zero_dut;
     wire [3:0] number_ref;
     wire [3:0] number_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (zero_ref === zero_dut) && (number_ref === number_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_ref),
        .number(number_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_dut),
        .number(number_dut)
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
