module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [7:0] data_in,
    output reg valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] first, second;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 0; first <= 0; second <= 0; valid_out <= 0; data_out <= 0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (cnt == 2'd0) begin
                    first <= data_in;
                    cnt <= 2'd1;
                end else if (cnt == 2'd1) begin
                    data_out <= {first, data_in[7:4]};
                    second <= data_in;
                    valid_out <= 1'b1;
                    cnt <= 2'd2;
                end else begin
                    data_out <= {second[3:0], data_in};
                    valid_out <= 1'b1;
                    cnt <= 2'd0;
                end
            end
        end
    end
endmodule
