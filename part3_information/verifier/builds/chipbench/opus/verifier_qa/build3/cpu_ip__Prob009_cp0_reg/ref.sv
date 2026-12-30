// Reference: MIPS CP0 register file (OpenMIPS style), synchronous active-high reset.
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] REG_COUNT = 5'd9, REG_COMPARE = 5'd11, REG_STATUS = 5'd12,
                     REG_CAUSE = 5'd13, REG_EPC = 5'd14, REG_PRID = 5'd15, REG_CONFIG = 5'd16;

    task automatic take_exception(input [4:0] code, input bit always_update_epc);
        begin
            if (always_update_epc || status_o[1] == 1'b0) begin
                if (is_in_delayslot_i) begin
                    epc_o      <= current_inst_addr_i - 32'd4;
                    cause_o[31] <= 1'b1;
                end else begin
                    epc_o      <= current_inst_addr_i;
                    cause_o[31] <= 1'b0;
                end
            end
            status_o[1]  <= 1'b1;
            cause_o[6:2] <= code;
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    REG_COUNT:   count_o <= data_i;
                    REG_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    REG_STATUS:  status_o <= data_i;
                    REG_EPC:     epc_o <= data_i;
                    REG_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[23]  <= data_i[23];
                        cause_o[22]  <= data_i[22];
                    end
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h00000001: take_exception(5'd0,  1'b1);   // interrupt
                32'h00000008: take_exception(5'd8,  1'b0);   // syscall
                32'h0000000a: take_exception(5'd10, 1'b0);   // reserved instruction
                32'h0000000d: take_exception(5'd13, 1'b0);   // trap
                32'h0000000c: take_exception(5'd12, 1'b0);   // overflow
                32'h0000000e: status_o[1] <= 1'b0;           // eret
                default: ;
            endcase
        end
    end

    // Read port: combinational; 0 during reset; unlisted addresses keep the previous value.
    always @(*) begin
        if (rst) begin
            data_o = 32'd0;
        end else begin
            case (raddr_i)
                REG_COUNT:   data_o = count_o;
                REG_COMPARE: data_o = compare_o;
                REG_STATUS:  data_o = status_o;
                REG_CAUSE:   data_o = cause_o;
                REG_EPC:     data_o = epc_o;
                REG_PRID:    data_o = prid_o;
                REG_CONFIG:  data_o = config_o;
                default: ;
            endcase
        end
    end
endmodule
