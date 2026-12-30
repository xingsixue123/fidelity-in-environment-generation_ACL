module RefModule(
    input  wire         clk,
    input  wire         rst_n,
    input  wire         valid_in,
    input  wire [23:0]  data_in,
    output reg          valid_out,
    output reg  [127:0] data_out
);
    reg [127:0] acc;
    reg [3:0] idx;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0; data_out <= 128'd0; acc <= 128'd0; idx <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (idx)
                    4'd5: begin
                        data_out <= {acc[119:0], data_in[23:16]};
                        valid_out <= 1'b1;
                        acc <= {112'd0, data_in[15:0]};
                    end
                    4'd10: begin
                        data_out <= {acc[111:0], data_in[23:8]};
                        valid_out <= 1'b1;
                        acc <= {120'd0, data_in[7:0]};
                    end
                    4'd15: begin
                        data_out <= {acc[103:0], data_in[23:0]};
                        valid_out <= 1'b1;
                        acc <= 128'd0;
                    end
                    default: acc <= {acc[103:0], data_in};
                endcase
                idx <= idx + 4'd1;
            end
        end
    end
endmodule
