module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    // internal counter: set -> set_num, else +1 (mod 16)
    reg [3:0] num;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)   num <= 4'd0;
        else if (set) num <= set_num;
        else          num <= num + 4'd1;
    end

    // number and zero are registered from the internal counter (one more cycle)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            number <= num;
            zero   <= (num == 4'd0);
        end
    end
endmodule
