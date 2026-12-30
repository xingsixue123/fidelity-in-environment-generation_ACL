`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [7:0] data_in,
    output logic valid_a,
    output logic ready_b
);
    initial begin
        data_in = 8'b0;
        valid_a = 1'b0;
        ready_b = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            data_in = $urandom_range(0, 255);
            valid_a = $urandom_range(0, 1);
            ready_b = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            data_in = $urandom_range(0, 255);
            valid_a = $urandom_range(0, 1);
            ready_b = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    logic ready_a;
    logic valid_b;
    logic [9:0] data_out;
    logic ready_a_ref;
    logic valid_b_ref;
    logic [9:0] data_out_ref;
    logic ready_a_dut;
    logic valid_b_dut;
    logic [9:0] data_out_dut;


    stimulus_gen stim1 (
        .clk,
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(ready_a_ref === ready_a_dut && valid_b_ref === valid_b_dut && data_out_ref === data_out_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
