`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [7:0] in_A,
    output logic [7:0] in_B,
    output logic [1:0] in_operation
);
    initial begin
        in_A = 8'b0;
        in_B = 8'b0;
        in_operation = 2'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            in_A = $urandom_range(0, 255);
            in_B = $urandom_range(0, 255);
            in_operation = $urandom_range(0, 3);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            in_A = $urandom_range(0, 255);
            in_B = $urandom_range(0, 255);
            in_operation = $urandom_range(0, 3);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    logic [7:0] out_c;
    logic [7:0] out_c_ref;
    logic [7:0] out_c_dut;


    stimulus_gen stim1 (
        .clk,
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation)

    );

    RefModule good1 (
        .clk(clk),
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(out_c_ref === out_c_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
