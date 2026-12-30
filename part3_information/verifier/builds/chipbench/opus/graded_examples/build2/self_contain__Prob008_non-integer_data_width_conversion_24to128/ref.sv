module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] acc;   // most recent stream bits, newest input in the low 24 bits
    reg [3:0]   cnt;   // valid inputs received, modulo 16

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            acc       <= 128'd0;
            cnt       <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                acc <= {acc[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5:  begin data_out <= {acc[119:0], data_in[23:16]}; valid_out <= 1'b1; end
                    4'd10: begin data_out <= {acc[111:0], data_in[23:8]};  valid_out <= 1'b1; end
                    4'd15: begin data_out <= {acc[103:0], data_in};        valid_out <= 1'b1; end
                    default: ;
                endcase
            end
        end
    end
endmodule
