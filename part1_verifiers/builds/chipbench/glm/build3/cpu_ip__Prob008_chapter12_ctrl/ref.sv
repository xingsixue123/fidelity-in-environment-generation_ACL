module RefModule (
    input wire clk,
    input logic rst,
    input logic [31:0] excepttype_i,
    input logic [31:0] cp0_epc_i,
    input logic stallreq_from_if,
    input logic stallreq_from_id,
    input logic stallreq_from_ex,
    input logic stallreq_from_mem,
    output logic [31:0] new_pc,
    output logic flush,
    output logic [5:0] stall
);
    always @(*) begin
        if (rst) begin
            new_pc = 0;
            flush = 0;
            stall = 0;
        end else if (excepttype_i != 0) begin
            flush = 1;
            stall = 0;
            case (excepttype_i)
                32'h1: new_pc = 32'h20;
                32'h8, 32'ha, 32'hc, 32'hd: new_pc = 32'h40;
                32'he: new_pc = cp0_epc_i;
                default: new_pc = 32'h40;
            endcase
        end else begin
            flush = 0;
            new_pc = 0;
            if (stallreq_from_mem) stall = 6'b011111;
            else if (stallreq_from_ex) stall = 6'b001111;
            else if (stallreq_from_id) stall = 6'b000111;
            else if (stallreq_from_if) stall = 6'b000111;
            else stall = 0;
        end
    end
endmodule

