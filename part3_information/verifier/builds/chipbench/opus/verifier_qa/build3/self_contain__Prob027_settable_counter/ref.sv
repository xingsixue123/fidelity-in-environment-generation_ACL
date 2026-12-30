// Reference: internal hex counter (set / increment), number and zero are a
// registered copy (one more cycle). Async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)   cnt <= 4'd0;
        else if (set) cnt <= set_num;
        else          cnt <= cnt + 4'd1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
