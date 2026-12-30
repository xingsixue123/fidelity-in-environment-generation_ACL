`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic valid_a,
    output logic data_a,
    input wire ready_a,
    input wire valid_b,
    input wire [5:0] data_b
);
    initial begin
        rst_n <= 0; valid_a <= 0; data_a <= 0; @(posedge clk); #1 rst_n <= 1;
        @(posedge clk);
        repeat (200) begin
            repeat (6) begin valid_a <= 1; data_a <= $urandom & 1; @(posedge clk); if (($urandom & 7) == 0) begin valid_a <= 0; @(posedge clk); end end
            valid_a <= 0; repeat (3) @(posedge clk);
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic valid_a;
     logic data_a;
     wire ready_a_ref;
     wire ready_a_dut;
     wire valid_b_ref;
     wire valid_b_dut;
     wire [5:0] data_b_ref;
     wire [5:0] data_b_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (ready_a_ref === ready_a_dut) && (valid_b_ref === valid_b_dut) && (data_b_ref === data_b_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut)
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
