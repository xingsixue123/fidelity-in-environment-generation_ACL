`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk_fast,
    input  clk_slow,
    output logic rst_n,
    output logic data_in,
    input wire data_out
);
    initial begin
        rst_n <= 0; data_in <= 0; repeat (3) @(posedge clk_fast); #1 rst_n <= 1;
        repeat (120) begin
            @(posedge clk_fast); data_in <= ($urandom & 15) == 0;
        end
        #1;
    end
endmodule

module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    initial forever #1 clk_fast = ~clk_fast;
    initial forever #10 clk_slow = ~clk_slow;
     logic rst_n;
     logic data_in;
     wire data_out_ref;
     wire data_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (data_out_ref === data_out_dut);
    stimulus_gen stim1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in)
    );

    RefModule good1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref)
    );

    TopModule top_module1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut)
    );

    always @(posedge clk_fast, negedge clk_fast or posedge clk_slow, negedge clk_slow, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #400000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
