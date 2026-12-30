module Ref_decoder_38 (
    input  logic E,
    input  logic A0,
    input  logic A1,
    input  logic A2,
    output logic Y0n,
    output logic Y1n,
    output logic Y2n,
    output logic Y3n,
    output logic Y4n,
    output logic Y5n,
    output logic Y6n,
    output logic Y7n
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
            endcase
        end
    end
endmodule

module RefModule (
    input  logic A,
    input  logic B,
    input  logic Ci,
    output logic D,
    output logic Co
);
    logic Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n;

    Ref_decoder_38 u_dec (
        .E(1'b1), .A0(Ci), .A1(B), .A2(A),
        .Y0n(Y0n), .Y1n(Y1n), .Y2n(Y2n), .Y3n(Y3n),
        .Y4n(Y4n), .Y5n(Y5n), .Y6n(Y6n), .Y7n(Y7n)
    );

    assign D  = ~(Y1n & Y2n & Y4n & Y7n);
    assign Co = ~(Y1n & Y2n & Y3n & Y7n);
endmodule
