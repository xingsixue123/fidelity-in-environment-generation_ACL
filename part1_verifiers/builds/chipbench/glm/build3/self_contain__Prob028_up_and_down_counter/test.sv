`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic mode
);
    initial begin
        mode = 1'b0;
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            mode = $urandom_range(0, 1);
        end
        rst_n = 1'b0;
        @(posedge clk);
        rst_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            mode = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;


    logic mode;
    logic [3:0] number;
    logic zero;
    logic [3:0] number_ref;
    logic zero_ref;
    logic [3:0] number_dut;
    logic zero_dut;


    stimulus_gen stim1 (
        .clk,
        .rst_n(rst_n),
        .mode(mode)

    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(number_ref === number_dut && zero_ref === zero_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
