module RefModule(
    input clk, rst_n, vld_in, input [7:0] A, B,
    output logic [15:0] lcm_out, output logic [7:0] mcd_out, output logic vld_out
);
    logic [7:0] x, y; logic [15:0] prod; logic busy; logic [7:0] ta, tb;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin busy<=0; vld_out<=0; mcd_out<=0; lcm_out<=0; end
        else begin
            vld_out <= 0;
            if (!busy && vld_in) begin busy<=1; x<=A; y<=B; prod<=A*B; end
            else if (busy) begin
                if (x == 0 || y == 0) begin
                    busy<=0; vld_out<=1; mcd_out<=x | y; lcm_out<=0;
                end else if (x == y) begin
                    busy<=0; vld_out<=1; mcd_out<=x; lcm_out<=prod/x;
                end else if (x > y) x <= x-y;
                else y <= y-x;
            end
        end
    end
endmodule
