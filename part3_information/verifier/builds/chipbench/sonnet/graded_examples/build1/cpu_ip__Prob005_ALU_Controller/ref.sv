`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  wire [1:0] ALUOp,
    input  wire [6:0] Funct7,
    input  wire [2:0] Funct3,
    output reg  [3:0] Operation
);
    always @* begin
        case (ALUOp)
            2'b00: Operation = 4'b0010;
            2'b01: begin
                case (Funct3)
                    3'b000, 3'b010, 3'b011: Operation = 4'b1000;
                    3'b001:                 Operation = 4'b1001;
                    3'b100:                 Operation = 4'b1100;
                    3'b101:                 Operation = 4'b1101;
                    3'b110:                 Operation = 4'b1110;
                    default:                Operation = 4'b1111;   // 3'b111
                endcase
            end
            2'b10: begin
                case (Funct3)
                    3'b000:  Operation = (Funct7 == 7'b0100000) ? 4'b0110 : 4'b0010;
                    3'b001:  Operation = 4'b0100;
                    3'b010:  Operation = 4'b1100;
                    3'b011:  Operation = 4'b1110;
                    3'b100:  Operation = 4'b0011;
                    3'b101:  Operation = (Funct7 == 7'b0000000) ? 4'b0101 :
                                         (Funct7 == 7'b0100000) ? 4'b0111 : 4'b0000;
                    3'b110:  Operation = 4'b0001;
                    default: Operation = 4'b0000;                  // 3'b111
                endcase
            end
            default: Operation = 4'b1010;                          // 2'b11
        endcase
    end
endmodule
