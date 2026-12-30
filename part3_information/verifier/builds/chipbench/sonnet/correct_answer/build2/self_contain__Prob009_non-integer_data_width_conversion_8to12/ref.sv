// Reference model: 8-bit stream -> 12-bit words; every 3 inputs give 2 outputs (registered, valid_out for one cycle).
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] b0, b1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            b0        <= 8'd0;
            b1        <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin
                        b0  <= data_in;
                        cnt <= 2'd1;
                    end
                    2'd1: begin
                        b1        <= data_in;
                        data_out  <= {b0, data_in[7:4]};
                        valid_out <= 1'b1;
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {b1[3:0], data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
