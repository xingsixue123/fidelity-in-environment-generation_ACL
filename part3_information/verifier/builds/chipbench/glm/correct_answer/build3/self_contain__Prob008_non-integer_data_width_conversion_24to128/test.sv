`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic valid_in,
    output logic [23:0] data_in,
    input wire valid_out,
    input wire [127:0] data_out
);
    initial begin
        rst_n <= 0; valid_in <= 0; data_in <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (1200) begin valid_in <= 1; data_in <= $urandom; @(posedge clk); if (($urandom & 7) == 0) begin valid_in <= 0; @(posedge clk); end end
        valid_in <= 0; repeat (5) @(posedge clk);
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic valid_in;
     logic [23:0] data_in;
     wire valid_out_ref;
     wire valid_out_dut;
     wire [127:0] data_out_ref;
     wire [127:0] data_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (valid_out_ref === valid_out_dut) && (data_out_ref === data_out_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut)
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
