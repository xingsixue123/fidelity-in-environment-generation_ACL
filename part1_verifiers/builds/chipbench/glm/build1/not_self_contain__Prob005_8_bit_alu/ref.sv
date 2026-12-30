module RefModule(
    input  logic [7:0] in_A,
    input  logic [7:0] in_B,
    input  logic [1:0] in_operation,
    output logic [7:0] out_c
);
    always_comb begin
        case (in_operation)
            2'b00: out_c = in_A & in_B;
            2'b01: out_c = in_A | in_B;
            2'b10: out_c = in_A + in_B;
            2'b11: out_c = in_A + ~in_B;
        endcase
    end
endmodule
