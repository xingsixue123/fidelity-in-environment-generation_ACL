`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [7:0] data_in,
    output reg valid_out,
    output reg [11:0] data_out
);
    reg [1:0] index;
    reg [7:0] first_byte, second_byte;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            index <= 2'd0;
            first_byte <= 8'd0;
            second_byte <= 8'd0;
            valid_out <= 1'b0;
            data_out <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (index)
                    2'd0: begin
                        first_byte <= data_in;
                        index <= 2'd1;
                    end
                    2'd1: begin
                        data_out <= {first_byte, data_in[7:4]};
                        second_byte <= data_in;
                        valid_out <= 1'b1;
                        index <= 2'd2;
                    end
                    2'd2: begin
                        data_out <= {second_byte[3:0], data_in};
                        valid_out <= 1'b1;
                        index <= 2'd0;
                    end
                    default: index <= 2'd0;
                endcase
            end
        end
    end
endmodule
