module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    reg [7:0] first;
    reg [3:0] low4;
    reg [1:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out <= 12'd0;
            first <= 8'd0;
            low4 <= 4'd0;
            cnt <= 2'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (cnt == 2'd0) begin
                    first <= data_in;
                    cnt <= 2'd1;
                end else if (cnt == 2'd1) begin
                    data_out <= {first, data_in[7:4]};
                    valid_out <= 1'b1;
                    low4 <= data_in[3:0];
                    cnt <= 2'd2;
                end else begin
                    data_out <= {low4, data_in};
                    valid_out <= 1'b1;
                    cnt <= 2'd0;
                end
            end
        end
    end
endmodule
