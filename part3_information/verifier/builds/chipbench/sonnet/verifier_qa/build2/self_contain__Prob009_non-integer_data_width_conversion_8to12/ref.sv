module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] pos;      // 0: waiting for 1st input of a group, 1: for 2nd, 2: for 3rd
    reg [7:0] first;
    reg [3:0] low2;     // low nibble of the 2nd input

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos       <= 2'd0;
            first     <= 8'd0;
            low2      <= 4'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (pos)
                    2'd0: begin
                        first <= data_in;
                        pos   <= 2'd1;
                    end
                    2'd1: begin
                        data_out  <= {first, data_in[7:4]};
                        low2      <= data_in[3:0];
                        valid_out <= 1'b1;
                        pos       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {low2, data_in};
                        valid_out <= 1'b1;
                        pos       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
