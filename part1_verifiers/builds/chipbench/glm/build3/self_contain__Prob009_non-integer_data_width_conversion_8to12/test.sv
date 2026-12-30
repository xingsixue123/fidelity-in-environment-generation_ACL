`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic valid_in,
    output logic [7:0] data_in
);
    initial begin
        valid_in = 1'b0;
        data_in = 8'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            valid_in = $urandom_range(0, 1);
            data_in = $urandom_range(0, 255);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            valid_in = $urandom_range(0, 1);
            data_in = $urandom_range(0, 255);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic valid_in;
    logic [7:0] data_in;
    logic valid_out;
    logic [11:0] data_out;
    logic valid_out_ref;
    logic [11:0] data_out_ref;
    logic valid_out_dut;
    logic [11:0] data_out_dut;


    stimulus_gen stim1 (
        .clk,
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

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(valid_out_ref === valid_out_dut && data_out_ref === data_out_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
