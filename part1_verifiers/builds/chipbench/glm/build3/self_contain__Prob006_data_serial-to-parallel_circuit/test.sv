`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic valid_a,
    output logic data_a
);
    initial begin
        valid_a = 1'b0;
        data_a = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            valid_a = $urandom_range(0, 1);
            data_a = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            valid_a = $urandom_range(0, 1);
            data_a = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic valid_a;
    logic data_a;
    logic ready_a;
    logic valid_b;
    logic [5:0] data_b;
    logic ready_a_ref;
    logic valid_b_ref;
    logic [5:0] data_b_ref;
    logic ready_a_dut;
    logic valid_b_dut;
    logic [5:0] data_b_dut;


    stimulus_gen stim1 (
        .clk,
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(ready_a_ref === ready_a_dut && valid_b_ref === valid_b_dut && data_b_ref === data_b_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
