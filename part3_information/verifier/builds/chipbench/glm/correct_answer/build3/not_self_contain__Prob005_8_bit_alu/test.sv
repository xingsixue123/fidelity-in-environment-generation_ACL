`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [7:0] in_A,
    output logic [7:0] in_B,
    output logic [1:0] in_operation,
    input wire [7:0] out_c
);
    initial begin
        in_A <= 8'hff; in_B <= 8'h01; in_operation <= 0; #2;
        repeat (3000) begin in_A <= $urandom; in_B <= $urandom; in_operation <= $urandom & 3; #2; end
        #2;
    end
endmodule

module tb;
     logic [7:0] in_A;
     logic [7:0] in_B;
     logic [1:0] in_operation;
     wire [7:0] out_c_ref;
     wire [7:0] out_c_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (out_c_ref === out_c_dut);
    stimulus_gen stim1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation)
    );

    RefModule good1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref)
    );

    TopModule top_module1 (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut)
    );

    always @(in_A or in_B or in_operation) begin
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
