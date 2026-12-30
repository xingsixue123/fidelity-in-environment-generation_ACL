`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [7:0] A
);
    initial begin
        A = 8'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            A = $urandom_range(0, 255);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            A = $urandom_range(0, 255);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [7:0] A;
    logic [15:0] B;
    logic [15:0] B_ref;
    logic [15:0] B_dut;


    stimulus_gen stim1 (
        .clk,
        .A(A)

    );

    RefModule good1 (
        .clk(clk),
        .A(A),
        .B(B_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .A(A),
        .B(B_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(B_ref === B_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
