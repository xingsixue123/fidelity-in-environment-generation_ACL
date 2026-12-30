`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [7:0] A,
    input wire [15:0] B
);
    initial begin
        integer k;
        for (k=0; k<256; k=k+1) begin A <= k; #2; end
        #2;
    end
endmodule

module tb;
     logic [7:0] A;
     wire [15:0] B_ref;
     wire [15:0] B_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (B_ref === B_dut);
    stimulus_gen stim1 (
        .A(A)
    );

    RefModule good1 (
        .A(A),
        .B(B_ref)
    );

    TopModule top_module1 (
        .A(A),
        .B(B_dut)
    );

    always @(A) begin
        #1;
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
