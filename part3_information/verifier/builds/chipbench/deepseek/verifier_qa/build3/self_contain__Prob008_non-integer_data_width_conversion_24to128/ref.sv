`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [23:0] data_in,
    output reg valid_out,
    output reg [127:0] data_out
);
    reg [4:0] count;
    reg [127:0] acc;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 5'd0;
            acc <= 128'd0;
            valid_out <= 1'b0;
            data_out <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (count)
                    5'd5: begin
                        data_out <= {acc[119:0], data_in[23:16]};
                        acc <= {104'd0, data_in[15:0]};
                        valid_out <= 1'b1;
                        count <= 5'd6;
                    end
                    5'd10: begin
                        data_out <= {acc[111:0], data_in[23:8]};
                        acc <= {120'd0, data_in[7:0]};
                        valid_out <= 1'b1;
                        count <= 5'd11;
                    end
                    5'd15: begin
                        data_out <= {acc[103:0], data_in[23:0]};
                        acc <= 128'd0;
                        valid_out <= 1'b1;
                        count <= 5'd0;
                    end
                    default: begin
                        acc <= {acc[103:0], data_in};
                        count <= count + 5'd1;
                    end
                endcase
            end
        end
    end
endmodule
