module TopModule (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         valid_in,
    input  wire [23:0]  data_in,
    output reg          valid_out,
    output reg [127:0]  data_out
);
    reg [127:0] sr;     // most recent stream bits, newest 24 bits at the bottom
    reg [3:0]   cnt;    // valid inputs received, modulo 16

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            sr        <= 128'd0;
            cnt       <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                sr  <= {sr[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5: begin      // 6th input: 120 accumulated bits + data_in[23:16]
                        data_out  <= {sr[119:0], data_in[23:16]};
                        valid_out <= 1'b1;
                    end
                    4'd10: begin     // 11th input: 112 accumulated bits + data_in[23:8]
                        data_out  <= {sr[111:0], data_in[23:8]};
                        valid_out <= 1'b1;
                    end
                    4'd15: begin     // 16th input: 104 accumulated bits + data_in[23:0]
                        data_out  <= {sr[103:0], data_in[23:0]};
                        valid_out <= 1'b1;
                    end
                    default: ;
                endcase
            end
        end
    end
endmodule
