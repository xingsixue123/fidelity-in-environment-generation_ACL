module RefModule(
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output reg [7:0] out_c
);
    always @(*) begin
        case (in_operation)
            2'b00: out_c = in_A & in_B;
            2'b01: out_c = in_A | in_B;
            2'b10: out_c = in_A + in_B;
            2'b11: out_c = in_A + (~in_B);
            default: out_c = 8'd0;
        endcase
    end
endmodule
