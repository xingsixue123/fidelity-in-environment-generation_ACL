module Ref_decoder_38 (
    input      E,
    input      A0,
    input      A1,
    input      A2,
    output reg Y0n,
    output reg Y1n,
    output reg Y2n,
    output reg Y3n,
    output reg Y4n,
    output reg Y5n,
    output reg Y6n,
    output reg Y7n
);

    always @(*) begin
        {Y7n, Y6n, Y5n, Y4n, Y3n, Y2n, Y1n, Y0n} = 8'hFF;
        if (E) begin
            case ({A2, A1, A0})
                3'b000: Y0n = 1'b0;
                3'b001: Y1n = 1'b0;
                3'b010: Y2n = 1'b0;
                3'b011: Y3n = 1'b0;
                3'b100: Y4n = 1'b0;
                3'b101: Y5n = 1'b0;
                3'b110: Y6n = 1'b0;
                3'b111: Y7n = 1'b0;
                default: ;
            endcase
        end
    end

endmodule

module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);

    wire Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n;

    Ref_decoder_38 u_dec (
        .E   (1'b1),
        .A0  (Ci),
        .A1  (B),
        .A2  (A),
        .Y0n (Y0n),
        .Y1n (Y1n),
        .Y2n (Y2n),
        .Y3n (Y3n),
        .Y4n (Y4n),
        .Y5n (Y5n),
        .Y6n (Y6n),
        .Y7n (Y7n)
    );

    assign D  = ~(Y1n & Y2n & Y4n & Y7n);
    assign Co = ~(Y1n & Y2n & Y3n & Y7n);

endmodule
