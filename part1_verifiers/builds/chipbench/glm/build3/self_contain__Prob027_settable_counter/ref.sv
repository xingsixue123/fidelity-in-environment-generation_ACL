module RefModule (
    input wire clk,
    input logic rst_n,
    input logic set,
    input logic [3:0] set_num,
    output logic zero,
    output logic [3:0] number
);
    logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0;
            number <= 0;
            zero <= 0;
        end else begin
            if (set) count <= set_num;
            else count <= (count == 15) ? 0 : count + 1;
            number <= count;
            zero <= (number == 0);
        end
    end
endmodule

