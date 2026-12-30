`default_nettype wire

module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input       [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    reg [1:0] pos;      // position of the next input within a group of three bytes
    reg [7:0] first;
    reg [3:0] second_lo;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            pos       <= 2'd0;
            first     <= 8'd0;
            second_lo <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (pos)
                    2'd0: begin
                        first <= data_in;
                        pos   <= 2'd1;
                    end
                    2'd1: begin
                        second_lo <= data_in[3:0];
                        data_out  <= {first, data_in[7:4]};
                        valid_out <= 1'b1;
                        pos       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {second_lo, data_in};
                        valid_out <= 1'b1;
                        pos       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
