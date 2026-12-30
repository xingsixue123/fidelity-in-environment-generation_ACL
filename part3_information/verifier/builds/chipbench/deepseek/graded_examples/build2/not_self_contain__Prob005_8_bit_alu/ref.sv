module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    reg [7:0] r;
    always @(*) begin
        case (in_operation)
            2'b00: r = in_A & in_B;
            2'b01: r = in_A | in_B;
            2'b10: r = in_A + in_B;
            2'b11: r = in_A + (~in_B);
            default: r = 8'd0;
        endcase
    end
    assign out_c = r;
endmodule
