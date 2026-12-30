module RefModule (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         valid_in,
    input  wire [23:0]  data_in,
    output reg          valid_out,
    output reg  [127:0] data_out
);
    reg [127:0] sr;       // running shift register of all received 24-bit words (newest in the low bits)
    reg [3:0]  cnt;       // number of valid inputs received, modulo 16

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr        <= 128'b0;
            cnt       <= 4'd0;
            valid_out <= 1'b0;
            data_out  <= 128'b0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                sr  <= {sr[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5: begin
                        valid_out <= 1'b1;
                        data_out  <= {sr[119:0], data_in[23:16]};
                    end
                    4'd10: begin
                        valid_out <= 1'b1;
                        data_out  <= {sr[111:0], data_in[23:8]};
                    end
                    4'd15: begin
                        valid_out <= 1'b1;
                        data_out  <= {sr[103:0], data_in[23:0]};
                    end
                    default: ;
                endcase
            end
        end
    end
endmodule
