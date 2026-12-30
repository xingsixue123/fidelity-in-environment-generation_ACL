module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;      // position of the next byte within a group of three (0,1,2)
    reg [7:0] first;    // first byte of the group
    reg [7:0] second;   // second byte of the group

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            cnt       <= 2'd0;
            first     <= 8'd0;
            second    <= 8'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin
                        first <= data_in;
                        cnt   <= 2'd1;
                    end
                    2'd1: begin
                        second    <= data_in;
                        data_out  <= {first, data_in[7:4]};
                        valid_out <= 1'b1;
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {second[3:0], data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
