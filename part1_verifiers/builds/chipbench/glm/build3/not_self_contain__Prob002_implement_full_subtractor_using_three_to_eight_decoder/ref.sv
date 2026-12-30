module RefModule (
    input wire clk,
    input logic A,
    input logic B,
    input logic Ci,
    output logic D,
    output logic Co
);
    wire y0n, y1n, y2n, y3n, y4n, y5n, y6n, y7n;
    Ref_decoder_38 dec(.E(1'b1), .A0(B), .A1(Ci), .A2(A), .Y0n(y0n), .Y1n(y1n), .Y2n(y2n), .Y3n(y3n), .Y4n(y4n), .Y5n(y5n), .Y6n(y6n), .Y7n(y7n));
    assign D = ~(y1n & y2n & y4n & y7n);
    assign Co = ~(y1n & y2n & y3n & y7n);
endmodule


module Ref_decoder_38 (
    input E, A0, A1, A2,
    output reg Y0n, Y1n, Y2n, Y3n, Y4n, Y5n, Y6n, Y7n
);
    always @(*) begin
        if (!E) {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11111111;
        else case ({A2,A1,A0})
            3'b000: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b01111111;
            3'b001: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b10111111;
            3'b010: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11011111;
            3'b011: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11101111;
            3'b100: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11110111;
            3'b101: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11111011;
            3'b110: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11111101;
            3'b111: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11111110;
            default: {Y0n,Y1n,Y2n,Y3n,Y4n,Y5n,Y6n,Y7n} = 8'b11111111;
        endcase
    end
endmodule
