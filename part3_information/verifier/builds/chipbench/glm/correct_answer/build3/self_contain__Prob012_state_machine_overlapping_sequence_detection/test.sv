`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic data,
    input wire flag
);
    initial begin
        rst <= 0; data <= 0; @(posedge clk); #1 rst <= 1;
        repeat (400) @(posedge clk) data <= $urandom & 1;
        data <= 1; @(posedge clk); data <= 0; @(posedge clk); data <= 1; @(posedge clk); data <= 1; @(posedge clk); data <= 0; @(posedge clk); data <= 1; @(posedge clk); data <= 1; @(posedge clk); data <= 1;
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst;
     logic data;
     wire flag_ref;
     wire flag_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (flag_ref === flag_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst(rst),
        .data(data)
    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut)
    );

    always @(posedge clk, negedge clk, negedge rst) begin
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
