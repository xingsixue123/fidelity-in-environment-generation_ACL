module TopModule(
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [23:0] data_in,
    output reg    valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   cnt;     // input counter modulo 16
    reg [103:0] acc;     // accumulated bits (lower bits of the running word)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            cnt       <= 4'd0;
            acc       <= 104'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5: begin
                        data_out  <= {acc, data_in[23:16]};
                        valid_out <= 1'b1;
                    end
                    4'd10: begin
                        data_out  <= {acc[79:0], data_in[23:8]};
                        valid_out <= 1'b1;
                    end
                    4'd15: begin
                        data_out  <= {acc[103:0], data_in[23:0]} >> 0;
                        valid_out <= 1'b1;
                    end
                    default: ;
                endcase
                acc <= {acc[79:0], data_in};
            end
        end
    end
endmodule
