`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [7:0] data_in,
    output logic valid_a,
    output logic ready_b,
    input wire ready_a,
    input wire valid_b,
    input wire [9:0] data_out
);
    initial begin
        rst_n <= 0; data_in <= 0; valid_a <= 0; ready_b <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (500) begin
            repeat (4) begin valid_a <= 1; data_in <= $urandom; ready_b <= $urandom & 1; @(posedge clk); if (!ready_a) begin valid_a <= 0; end end
            valid_a <= 0; repeat (2) @(posedge clk);
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [7:0] data_in;
     logic valid_a;
     logic ready_b;
     wire ready_a_ref;
     wire ready_a_dut;
     wire valid_b_ref;
     wire valid_b_dut;
     wire [9:0] data_out_ref;
     wire [9:0] data_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (ready_a_ref === ready_a_dut) && (valid_b_ref === valid_b_dut) && (data_out_ref === data_out_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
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
