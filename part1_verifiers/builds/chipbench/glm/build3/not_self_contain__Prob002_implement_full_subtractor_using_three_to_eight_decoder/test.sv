`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic A,
    output logic B,
    output logic Ci
);
    initial begin
        A = 1'b0;
        B = 1'b0;
        Ci = 1'b0;
        @(posedge clk);
        repeat (400) begin
            @(posedge clk);
            A = $urandom_range(0, 1);
            B = $urandom_range(0, 1);
            Ci = $urandom_range(0, 1);
        end
        @(posedge clk);
        repeat (50) begin
            @(posedge clk);
            A = $urandom_range(0, 1);
            B = $urandom_range(0, 1);
            Ci = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;



    logic A;
    logic B;
    logic Ci;
    logic D;
    logic Co;
    logic D_ref;
    logic Co_ref;
    logic D_dut;
    logic Co_dut;


    stimulus_gen stim1 (
        .clk,
        .A(A),
        .B(B),
        .Ci(Ci)

    );

    RefModule good1 (
        .clk(clk),
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(D_ref === D_dut && Co_ref === Co_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
