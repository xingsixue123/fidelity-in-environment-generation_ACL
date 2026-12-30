`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic pass_request,
    input wire [7:0] clock,
    input wire red,
    input wire yellow,
    input wire green
);
    initial begin
        rst_n <= 0; pass_request <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (220) @(posedge clk) pass_request <= ($urandom & 7) == 0;
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic pass_request;
     wire [7:0] clock_ref;
     wire [7:0] clock_dut;
     wire red_ref;
     wire red_dut;
     wire yellow_ref;
     wire yellow_dut;
     wire green_ref;
     wire green_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (clock_ref === clock_dut) && (red_ref === red_dut) && (yellow_ref === yellow_dut) && (green_ref === green_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut)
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
