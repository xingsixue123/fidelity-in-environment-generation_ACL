// Reference model: 24-bit to 128-bit converter. Input counter modulo 16; at the 6th/11th/16th valid input
// the 128-bit word = {accumulated bits, data_in[23:16] / data_in[23:8] / data_in[23:0]} (first data in the
// high bits). valid_out is high for one cycle after that edge; data_out holds the last word.
// Asynchronous active-low reset clears valid_out, data_out, the count and the accumulated bits.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] sr;
    reg [3:0]   cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0; data_out <= 128'd0; sr <= 128'd0; cnt <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                sr  <= {sr[103:0], data_in};
                cnt <= cnt + 4'd1;
                if (cnt == 4'd5)  begin data_out <= {sr[119:0], data_in[23:16]}; valid_out <= 1'b1; end
                if (cnt == 4'd10) begin data_out <= {sr[111:0], data_in[23:8]};  valid_out <= 1'b1; end
                if (cnt == 4'd15) begin data_out <= {sr[103:0], data_in};        valid_out <= 1'b1; end
            end
        end
    end
endmodule
