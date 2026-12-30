`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [3:0] A_in,
    output logic [3:0] B_in,
    output logic C_1
);
    initial begin
        A_in = 4'b0;
        B_in = 4'b0;
        C_1 = 1'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            A_in = $urandom_range(0, 15);
            B_in = $urandom_range(0, 15);
            C_1 = $urandom_range(0, 1);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            A_in = $urandom_range(0, 15);
            B_in = $urandom_range(0, 15);
            C_1 = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    logic [3:0] S;
    logic CO;
    logic [3:0] S_ref;
    logic CO_ref;
    logic [3:0] S_dut;
    logic CO_dut;


    stimulus_gen stim1 (
        .clk,
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1)

    );

    RefModule good1 (
        .clk(clk),
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(S_ref === S_dut && CO_ref === CO_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
